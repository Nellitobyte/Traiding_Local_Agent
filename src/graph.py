from typing import Dict, Any, TypedDict
from langgraph.graph import StateGraph, END
from src.agents.agente_interne import node_agente_interne
from src.agents.agente_esterne import node_agente_esterne
from src.agents.agente_trend_journal import (
    node_agente_trend,
    node_agente_journal,
)
from src.agents.llm_decisionale import node_llm_decisionale
from src.agents.agente_esecuzione import node_agente_esecuzione


# Definizione dello Stato Condiviso tra gli Agenti
class TradingState(TypedDict):
    # Contesto dell'iterazione corrente
    current_date: str
    current_symbol: str
    broker_instance: Any

    # Dati grezzi in input
    market_data: Dict[str, Any]      # {price_bid, price_ask, d1_ema50, ...}
    external_data: Dict[str, Any]    # {vix, high_impact_news_soon}
    account_state: Dict[str, Any]    # {balance, open_positions, ...}

    # Output degli Agenti Periferici
    internal_analysis: Dict[str, Any]  # {is_blocked: bool, reason: str}
    external_analysis: Dict[str, Any]  # {is_blocked: bool, reason: str}
    trend_analysis: Dict[str, Any]     # {trend_d1, setup_h4, is_valid}

    # Output del LLM Decisionale
    llm_decision: Dict[str, Any]       # {action, size, sl, tp, reasoning}

    # Log per il Journal
    journal_entry: str


def create_graph():
    """Costruisce e restituisce il grafo compilato LangGraph."""
    workflow = StateGraph(TradingState)

    # Aggiunta dei nodi
    workflow.add_node("AgenteInterne", node_agente_interne)
    workflow.add_node("AgenteEsterne", node_agente_esterne)
    workflow.add_node("AgenteTrend", node_agente_trend)
    workflow.add_node("LLMDecisionale", node_llm_decisionale)
    workflow.add_node("AgenteEsecutore", node_agente_esecuzione)
    workflow.add_node("AgenteJournal", node_agente_journal)

    # Flusso di controllo logico
    workflow.set_entry_point("AgenteInterne")
    workflow.add_edge("AgenteInterne", "AgenteEsterne")
    workflow.add_edge("AgenteEsterne", "AgenteTrend")
    workflow.add_edge("AgenteTrend", "LLMDecisionale")
    workflow.add_edge("LLMDecisionale", "AgenteEsecutore")
    workflow.add_edge("AgenteEsecutore", "AgenteJournal")
    workflow.add_edge("AgenteJournal", END)

    return workflow.compile()
