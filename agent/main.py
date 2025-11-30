import asyncio
import os
import sys
import logging
from dotenv import load_dotenv

# Semantic Kernel imports
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion
from semantic_kernel.functions import kernel_function
from semantic_kernel.contents import ChatHistory

# MCP imports
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Load environment variables
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

# Configure logging
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

class MCPPlugin:
    """
    A Semantic Kernel Plugin that wraps MCP tools.
    This allows the Kernel to invoke tools exposed by the MCP server.
    """
    def __init__(self, session: ClientSession):
        self.session = session

    @kernel_function(description="Search for IT tickets using hybrid retrieval (vector + keyword).")
    async def search_tickets(self, query: str) -> str:
        """Search for tickets."""
        result = await self.session.call_tool("search_tickets", arguments={"query": query})
        return self._extract_text(result)

    @kernel_function(description="Get detailed information for a specific ticket.")
    async def get_ticket_details(self, ticket_id: str) -> str:
        """Get ticket details."""
        result = await self.session.call_tool("get_ticket_details", arguments={"ticket_id": ticket_id})
        return self._extract_text(result)

    @kernel_function(description="Get related tickets and entities from the knowledge graph.")
    async def get_ticket_relationships(self, ticket_id: str) -> str:
        """Get ticket relationships."""
        result = await self.session.call_tool("get_ticket_relationships", arguments={"ticket_id": ticket_id})
        return self._extract_text(result)

    @kernel_function(description="Submit an analysis or insight for a specific ticket.")
    async def submit_ticket_analysis(self, ticket_id: str, analysis: str) -> str:
        """Submit analysis."""
        result = await self.session.call_tool("submit_ticket_analysis", arguments={"ticket_id": ticket_id, "analysis": analysis})
        return self._extract_text(result)

    def _extract_text(self, result) -> str:
        text = ""
        if result.content:
            for content in result.content:
                if content.type == "text":
                    text += content.text
        return text

async def main():
    # 1. Initialize Kernel
    kernel = Kernel()

    # 2. Add Azure OpenAI Chat Service
    service_id = "chat"
    kernel.add_service(
        AzureChatCompletion(
            service_id=service_id,
            deployment_name=os.getenv("CHAT_COMPLETION_MODEL"),
            endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            api_key=os.getenv("AZURE_OPENAI_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
        )
    )

    # 3. Start MCP Server and Connect
    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.abspath(os.path.join(os.path.dirname(__file__), "../mcp_server/src"))
    
    server_params = StdioServerParameters(
        command="python3", 
        args=["-m", "mcp_server.app"],
        env=env
    )

    print("🔌 Starting MCP Server and connecting Semantic Kernel...")
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            # 4. Register MCP Plugin
            mcp_plugin = MCPPlugin(session)
            kernel.add_plugin(mcp_plugin, plugin_name="IT_Ticket_Tools")
            
            print("✅ Agent Ready! (Powered by Semantic Kernel)")
            print("Type 'quit' to exit.")

            # 5. Chat Loop
            history = ChatHistory()
            history.add_system_message("You are an expert IT Support Agent. Use the available tools to investigate and solve user queries. Always cite ticket IDs.")

            while True:
                try:
                    user_input = input("\nYou: ")
                except EOFError:
                    break
                    
                if user_input.lower() in ["quit", "exit"]:
                    break

                history.add_user_message(user_input)
                
                # Get chat completion service
                chat_service = kernel.get_service(service_id)
                
                # Enable auto function calling
                from semantic_kernel.connectors.ai.open_ai import AzureChatPromptExecutionSettings
                from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior

                settings = AzureChatPromptExecutionSettings(
                    function_choice_behavior=FunctionChoiceBehavior.Auto()
                )

                print("🤖 Thinking...", end="", flush=True)
                
                try:
                    response = await chat_service.get_chat_message_content(
                        chat_history=history,
                        settings=settings,
                        kernel=kernel
                    )
                    
                    print("\r", end="") # Clear thinking line
                    print(f"Agent: {response.content}")
                    history.add_message(response)
                    
                except Exception as e:
                    print(f"\nError: {e}")

if __name__ == "__main__":
    asyncio.run(main())
