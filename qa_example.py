from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from kpr_copilot.context import Context
from kpr_copilot.graph import build_graph
from kpr_copilot.qa import build_qa_graph


def ask_choice(label: str, choices: tuple) -> str:
    while True:
        answer = input(f"{label} [{'/'.join(choices)}]: ").strip()
        if answer in choices:
            return answer
        print("Pilihan tidak dikenal.")


def ask_correction(extracted: dict) -> dict:
    # Hanya nilai tunggal. Daftar (mutasi, fasilitas kredit) tidak bisa dikoreksi di sini.
    fields = {
        document: {k: v for k, v in data.items() if not isinstance(v, (list, dict))}
        for document, data in extracted.items()
        if data
    }
    fields = {document: values for document, values in fields.items() if values}

    document = ask_choice("Dokumen", tuple(fields))
    for name, value in fields[document].items():
        print(f"  {name} = {value}")
    field = ask_choice("Field", tuple(fields[document]))

    old = fields[document][field]
    convert = int if old is None else type(old)
    while True:
        try:
            value = convert(input("Nilai baru: ").strip())
            break
        except ValueError:
            print("Format nilai salah.")

    return {
        "action": "correct",
        "corrections": [{"document": document, "field": field, "value": value}],
        "reason": input("Alasan: ").strip(),
    }


def ask_decision() -> dict:
    return {
        "action": "decide",
        "decision": ask_choice("Keputusan", ("approved", "rejected")),
        "reason": input("Alasan: ").strip(),
    }


graph = build_graph(checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "berkas-01"}}
state = graph.invoke(
    {"application_dir": "data/berkas/kasus-01"}, config, context=Context()
)

# Graph berhenti di node review. Ulangi sampai Analis memberi keputusan.
while "__interrupt__" in state:
    payload = state["__interrupt__"][0].value
    print("\n=== REVIEW ===")
    print(payload["memo"])
    print(f"\nRekomendasi: {payload['recommendation']} | DSR: {state.get('dsr')}")
    for finding in state.get("findings", []):
        print(f"Temuan: {finding['code']} - {finding['message']}")

    if ask_choice("Aksi", ("correct", "decide")) == "correct":
        resume = ask_correction(payload["extracted"])
    else:
        resume = ask_decision()
    state = graph.invoke(Command(resume=resume), config, context=Context())

result = graph.get_state(config).values
print(f"\nKeputusan: {result['decision']}")

qa = build_qa_graph(checkpointer=InMemorySaver())
qa_config = {"configurable": {"thread_id": "qa-berkas-01"}}

print("\n=== TANYA JAWAB === (Enter kosong untuk selesai)")
while question := input("\nPertanyaan: ").strip():
    answer = qa.invoke(
        {"messages": [HumanMessage(content=question)], "result": dict(result)},
        qa_config,
        context=Context(),
    )
    print(answer["messages"][-1].content)
