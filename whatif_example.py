import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver

from kpr_copilot.graph import build_graph
from kpr_copilot.whatif import what_if

conn = sqlite3.connect("review.sqlite", check_same_thread=False)
graph = build_graph(checkpointer=SqliteSaver(conn))
config = {"configurable": {"thread_id": "berkas-01"}}

original = graph.get_state(config).values
print("asli:", original["dsr"], original["ltv"], original["recommendation"])

branch = what_if(graph, config, tenor_months=84, down_payment=200000000)
print("cabang:", branch["dsr"], branch["ltv"], branch["recommendation"])
print("pinjaman cabang:", branch["extracted"]["application_form"]["loan_amount"])
print("keputusan cabang:", branch["decision"])

conn.close()