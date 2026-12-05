"""FinSaathi for frontline staff on Vertex AI Agent Engine (G6). `adk web gemini/agent_engine` serves it locally."""

from finsaathi_staff import agent as agent

root_agent = agent.build_staff_agent()
