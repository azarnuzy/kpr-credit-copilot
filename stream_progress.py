import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver

from kpr_copilot.context import Context
from kpr_copilot.graph import build_graph

conn = sqlite3.connect("review.sqlite", check_same_thread=False)
graph = build_graph(checkpointer=SqliteSaver(conn))
config = {"configurable": {"thread_id": "berkas-stream"}}

for chunk in graph.stream(
    {"application_dir": "data/berkas/kasus-01"},
    config,
    context=Context(),
    stream_mode="updates",
):
    for name, update in chunk.items():
        if name == "__interrupt__":
            print(name, "menunggu Analis")
        else:
            print(name, list(update.keys()))

conn.close()