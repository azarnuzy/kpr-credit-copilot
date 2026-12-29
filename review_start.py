import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver

from kpr_copilot.context import Context
from kpr_copilot.graph import build_graph

conn = sqlite3.connect("review.sqlite", check_same_thread=False)
graph = build_graph(checkpointer=SqliteSaver(conn))

config = {"configurable": {"thread_id": "berkas-01"}}
result = graph.invoke(
    {"application_dir": "data/berkas/kasus-01"}, config, context=Context()
)
print("rekomendasi:", result["__interrupt__"][0].value["recommendation"])
print("memo:", result["__interrupt__"][0].value["memo"])

conn.close()