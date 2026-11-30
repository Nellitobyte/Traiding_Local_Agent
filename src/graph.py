from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, StateGraph

from src.agents.agente_esecuzione import node_agente_esecuzione
from src.agents.agente_esterne import node_agente_esterne
from src.agents.agente_interne import node_agente_interne
from src.agents.agente_trend_journal import node_agente_journal, node_agente_trend
from src.agents.llm_decisionale import node_llm_decisionale
from src.agents.llm_gestione_posizione import node_llm_gestione_posizione


class TradingState(TypedDict, total=False):
    """Pure JSON-serializable state propagated through the LangGraph DAG."""

    current_date: str
    current_symbol: str
    h24_mode: bool

    market_data: Dict[str, Any]
    external_data: Dict[str, Any]
    account_state: Dict[str, Any]
    position_data: Optional[Dict[str, Any]]

    internal_analysis: Dict[str, Any]
    external_analysis: Dict[str, Any]
    trend_analysis: Dict[str, Any]

    llm_decision: Dict[str, Any]
    position_decision: Dict[str, Any]
    execution_result: Dict[str, Any]
    journal_entry: str


def _route_after_internal(state: TradingState) -> str:
    if state.get("position_data"):
        return "AgenteEsterne"
    if (state.get("internal_analysis") or {}).get("is_blocked"):
        return END
    return "AgenteEsterne"


def _route_after_external(state: TradingState) -> str:
    if state.get("position_data"):
        return "LLMGestionePosizione"
    if (state.get("external_analysis") or {}).get("is_blocked"):
        return END
    return "AgenteTrend"


def _route_after_trend(state: TradingState) -> str:
    if (state.get("trend_analysis") or {}).get("is_valid"):
        return "LLMDecisionale"
    return END


def _route_after_decision(state: TradingState) -> str:
    action = str((state.get("llm_decision") or {}).get("action", "HOLD")).upper()
    if action in ("BUY", "SELL"):
        return "AgenteEsecutore"
    return END


def _route_after_position_mgmt(state: TradingState) -> str:
    action = str((state.get("position_decision") or {}).get("action", "HOLD")).upper()
    if action in ("CLOSE", "UPDATE"):
        return "AgenteEsecutore"
    return END


def create_graph(checkpointer: Any = None):
    """Compile and return the conditional LangGraph trading DAG."""
    workflow = StateGraph(TradingState)

    workflow.add_node("AgenteInterne", node_agente_interne)
    workflow.add_node("AgenteEsterne", node_agente_esterne)
    workflow.add_node("AgenteTrend", node_agente_trend)
    workflow.add_node("LLMDecisionale", node_llm_decisionale)
    workflow.add_node("LLMGestionePosizione", node_llm_gestione_posizione)
    workflow.add_node("AgenteEsecutore", node_agente_esecuzione)
    workflow.add_node("AgenteJournal", node_agente_journal)

    workflow.set_entry_point("AgenteInterne")

    workflow.add_conditional_edges(
        "AgenteInterne",
        _route_after_internal,
        {"AgenteEsterne": "AgenteEsterne", END: END},
    )
    workflow.add_conditional_edges(
        "AgenteEsterne",
        _route_after_external,
        {
            "LLMGestionePosizione": "LLMGestionePosizione",
            "AgenteTrend": "AgenteTrend",
            END: END,
        },
    )
    workflow.add_conditional_edges(
        "AgenteTrend",
        _route_after_trend,
        {"LLMDecisionale": "LLMDecisionale", END: END},
    )
    workflow.add_conditional_edges(
        "LLMDecisionale",
        _route_after_decision,
        {"AgenteEsecutore": "AgenteEsecutore", END: END},
    )
    workflow.add_conditional_edges(
        "LLMGestionePosizione",
        _route_after_position_mgmt,
        {"AgenteEsecutore": "AgenteEsecutore", END: END},
    )

    workflow.add_edge("AgenteEsecutore", "AgenteJournal")
    workflow.add_edge("AgenteJournal", END)

    return workflow.compile(checkpointer=checkpointer)


def _dummy_type_anchor() -> List[str]:
    return []
