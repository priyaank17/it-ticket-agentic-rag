#!/usr/bin/env python3
"""
Simple test script to verify the agent is working.
This sends a test query to the agent programmatically.
"""
import asyncio
import os
from dotenv import load_dotenv
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion
from semantic_kernel.functions import kernel_function
from semantic_kernel.contents import ChatHistory
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()

class MCPPlugin:
    def __init__(self, session: ClientSession):
        self.session = session

    @kernel_function(description="Search for IT tickets")
    async def search_tickets(self, query: str) -> str:
        result = await self.session.call_tool("search_tickets", arguments={"query": query})
        text = ""
        if result.content:
            for content in result.content:
                if content.type == "text":
                    text += content.text
        return text

async def test_agent():
    kernel = Kernel()
    kernel.add_service(
        AzureChatCompletion(
            service_id="chat",
            deployment_name=os.getenv("CHAT_COMPLETION_MODEL"),
            endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            api_key=os.getenv("AZURE_OPENAI_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
        )
    )

    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.abspath("mcp_server/src")
    
    server_params = StdioServerParameters(
        command="python3", 
        args=["-m", "mcp_server.app"],
        env=env
    )

    print("🧪 Testing Agent...")
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            mcp_plugin = MCPPlugin(session)
            kernel.add_plugin(mcp_plugin, plugin_name="IT_Ticket_Tools")
            
            print("✅ Agent initialized")
            print("📤 Sending test query: 'Find network issues'")
            
            history = ChatHistory()
            history.add_system_message("You are an IT support agent. Use tools to answer queries.")
            history.add_user_message("Find network issues")
            
            chat_service = kernel.get_service("chat")
            
            from semantic_kernel.connectors.ai.open_ai import AzureChatPromptExecutionSettings
            from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior

            settings = AzureChatPromptExecutionSettings(
                function_choice_behavior=FunctionChoiceBehavior.Auto()
            )

            response = await chat_service.get_chat_message_content(
                chat_history=history,
                settings=settings,
                kernel=kernel
            )
            
            print(f"\n📥 Agent Response:\n{response.content}\n")
            print("✅ Test complete!")

if __name__ == "__main__":
    asyncio.run(test_agent())
