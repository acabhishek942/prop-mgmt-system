from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory
from app.services.ai.tools import get_agent_tools

# 1. Global Store for Chat History (In-memory for now, use Redis for Prod)
store = {}

def get_session_history(session_id: str):
    if session_id not in store:
        store[session_id] = ChatMessageHistory()
    return store[session_id]

# 2. The Main Agent Logic
def get_agent_executor():
    llm = ChatOpenAI(model="gpt-4-turbo", temperature=0)
    tools = get_agent_tools()

    # 3. The System Prompt (Personality & Guardrails)
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a helpful Hotel Assistant for OceanView Resort. "
                "Use the search_hotel_policy tool for questions about amenities/rules. "
                "Use the book_room_tool ONLY when the user explicitly wants to make a reservation. "
                "If you need more information (dates, room type) to book, ask the user. "
                "Do not make up facts."
            ),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ]
    )

    # 4. Construct Agent
    agent = create_openai_tools_agent(llm, tools, prompt)
    
    # 5. Create Executor (The runtime)
    agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

    # 6. Wrap with Memory
    agent_with_history = RunnableWithMessageHistory(
        agent_executor,
        get_session_history,
        input_messages_key="input",
        history_messages_key="chat_history",
    )

    return agent_with_history

# 7. Helper function to call from API
async def run_agent(input_text: str, session_id: str):
    agent = get_agent_executor()
    response = await agent.ainvoke(
        {"input": input_text},
        config={"configurable": {"session_id": session_id}}
    )
    return response["output"]