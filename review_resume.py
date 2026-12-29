import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from kpr_copilot.context import Context
from kpr_copilot.graph import build_graph

conn = sqlite3.connect("review.sqlite", check_same_thread=False)
graph = build_graph(checkpointer=SqliteSaver(conn))
config = {"configurable": {"thread_id": "berkas-01"}}

# The Analyst corrects one number. The graph recalculates without reading the PDF again.
graph.invoke(
    Command(
        resume={
            "action": "correct",
            "corrections": [
                {"document": "payslip", "field": "net_salary", "value": 20000000}
            ],
            "reason": "Salah baca slip gaji.",
        }
    ),
    config,
    context=Context(),
)

# The graph stops at review again. Now the Analyst makes a Decision.
graph.invoke(
    Command(
        resume={
            "action": "decide",
            "decision": "rejected",
            "reason": "Data pendukung belum lengkap.",
        }
    ),
    config,
    context=Context(),
)

state = graph.get_state(config).values
print(state["correction_history"])
print(state["decision"])
print(state["memo"])
conn.close()