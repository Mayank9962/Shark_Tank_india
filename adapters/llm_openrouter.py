"""
OpenRouter LLM client adapter for AI Shark Tank.
Handles communication with OpenRouter API using DeepSeek model.
"""

import os
import json
import time
import logging
from typing import Dict, List, Optional, Any
import requests
from tenacity import retry, stop_after_attempt, wait_exponential
from pydantic import BaseModel

logger = logging.getLogger(__name__)

class OpenRouterConfig(BaseModel):
    """Configuration for OpenRouter API"""
    model_config = {"protected_namespaces": ()}
    
    api_key: str
    base_url: str = "https://openrouter.ai/api/v1"
    model_id: str = "deepseek/deepseek-chat"
    timeout_seconds: int = 60
    max_retries: int = 3

class ChatMessage(BaseModel):
    """Chat message structure"""
    role: str  # system, user, assistant
    content: str

class ChatResponse(BaseModel):
    """Chat completion response"""
    content: str
    model: str
    usage: Dict[str, int]
    finish_reason: str
    response_time: float

class OpenRouterClient:
    """
    OpenRouter API client for LLM interactions.
    
    Handles authentication, retries, and response parsing for OpenRouter API.
    """
    
    def __init__(self, config: Optional[OpenRouterConfig] = None):
        if config is None:
            config = self._load_config_from_env()
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://ai-shark-tank.local",  # Required by OpenRouter
            "X-Title": "AI Shark Tank Agent"  # Optional but recommended
        })
    
    def _load_config_from_env(self) -> OpenRouterConfig:
        """Load configuration from environment variables"""
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY environment variable is required")
        
        return OpenRouterConfig(
            api_key=api_key,
            base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
            model_id=os.getenv("MODEL_ID", "deepseek/deepseek-chat"),
            timeout_seconds=int(os.getenv("REQUEST_TIMEOUT_S", "60")),
            max_retries=int(os.getenv("MAX_RETRIES", "3"))
        )
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        reraise=True
    )
    def chat_completion(
        self,
        messages: List[ChatMessage],
        temperature: float = 0.8,
        max_tokens: int = 2000,
        top_p: float = 0.9,
        stream: bool = False
    ) -> ChatResponse:
        """
        Send chat completion request to OpenRouter API.
        
        Args:
            messages: List of chat messages
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens to generate
            top_p: Nucleus sampling parameter
            stream: Whether to stream the response
            
        Returns:
            ChatResponse with generated content and metadata
        """
        start_time = time.time()
        
        payload = {
            "model": self.config.model_id,
            "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "top_p": top_p,
            "stream": stream
        }
        
        try:
            response = self.session.post(
                f"{self.config.base_url}/chat/completions",
                json=payload,
                timeout=self.config.timeout_seconds
            )
            
            # Get error details before raising
            if response.status_code != 200:
                try:
                    error_data = response.json()
                    error_msg = error_data.get('error', {})
                    if isinstance(error_msg, dict):
                        error_text = error_msg.get('message', str(error_msg))
                    else:
                        error_text = str(error_msg)
                    logger.error(f"OpenRouter API error {response.status_code}: {error_text}")
                    logger.error(f"Request URL: {self.config.base_url}/chat/completions")
                    logger.error(f"Model: {self.config.model_id}")
                    raise Exception(f"OpenRouter API error ({response.status_code}): {error_text}")
                except:
                    raise Exception(f"OpenRouter API error ({response.status_code}): {response.text}")
            
            data = response.json()
            
            if "error" in data:
                error_msg = data['error']
                if isinstance(error_msg, dict):
                    error_text = error_msg.get('message', str(error_msg))
                else:
                    error_text = str(error_msg)
                raise Exception(f"OpenRouter API error: {error_text}")
            
            choice = data["choices"][0]
            usage = data.get("usage", {})
            
            response_time = time.time() - start_time
            
            logger.info(f"OpenRouter completion: {usage.get('total_tokens', 0)} tokens in {response_time:.2f}s")
            
            return ChatResponse(
                content=choice["message"]["content"],
                model=data.get("model", self.config.model_id),
                usage=usage,
                finish_reason=choice.get("finish_reason", "unknown"),
                response_time=response_time
            )
            
        except requests.exceptions.RequestException as e:
            logger.error(f"OpenRouter API request failed: {e}")
            raise
        except Exception as e:
            logger.error(f"OpenRouter chat completion error: {e}")
            raise

    def chat(
        self, 
        prompt_blocks: List[Dict[str, str]], 
        model_id: Optional[str] = None,
        temperature: float = 0.8, 
        max_tokens: int = 2000,
        top_p: float = 0.9
    ) -> Dict[str, Any]:
        """
        Simplified chat interface compatible with orchestrator expectations.
        
        Args:
            prompt_blocks: List of {"role": "system/user/assistant", "content": "..."}
            model_id: Model to use (defaults to config model)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            top_p: Nucleus sampling parameter
            
        Returns:
            Dict with response content and metadata
        """
        # Convert prompt blocks to ChatMessage objects
        messages = [
            ChatMessage(role=block["role"], content=block["content"]) 
            for block in prompt_blocks
        ]
        
        # Override model if specified
        original_model = self.config.model_id
        if model_id:
            self.config.model_id = model_id
        
        try:
            response = self.chat_completion(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=top_p
            )
            
            return {
                "content": response.content,
                "model": response.model,
                "usage": response.usage,
                "finish_reason": response.finish_reason,
                "response_time": response.response_time,
                "success": True
            }
            
        except Exception as e:
            logger.error(f"Chat completion failed: {e}")
            return {
                "content": f"Error: {str(e)}",
                "model": self.config.model_id,
                "usage": {"total_tokens": 0},
                "finish_reason": "error",
                "response_time": 0.0,
                "success": False,
                "error": str(e)
            }
        finally:
            # Restore original model
            self.config.model_id = original_model

    def test_connection(self) -> bool:
        """
        Test the OpenRouter API connection.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            test_messages = [
                ChatMessage(role="user", content="Hello, this is a connection test.")
            ]
            
            response = self.chat_completion(
                messages=test_messages,
                temperature=0.1,
                max_tokens=50
            )
            
            return response.finish_reason != "error"
            
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False

    def get_available_models(self) -> List[str]:
        """
        Get list of available models from OpenRouter.
        
        Returns:
            List of model IDs
        """
        try:
            response = self.session.get(f"{self.config.base_url}/models")
            response.raise_for_status()
            
            data = response.json()
            return [model["id"] for model in data.get("data", [])]
            
        except Exception as e:
            logger.error(f"Failed to get available models: {e}")
            return [self.config.model_id]  # Return default model as fallback

# Global client instance
_client_instance: Optional[OpenRouterClient] = None

def get_openrouter_client() -> OpenRouterClient:
    """
    Get or create global OpenRouter client instance.
    
    Returns:
        OpenRouterClient instance
    """
    global _client_instance
    
    if _client_instance is None:
        _client_instance = OpenRouterClient()
    
    return _client_instance

def create_chat_messages(system_prompt: str, user_prompt: str, developer_prompt: Optional[str] = None) -> List[ChatMessage]:
    """
    Helper function to create properly formatted chat messages.
    
    Args:
        system_prompt: System instruction
        user_prompt: User input/query
        developer_prompt: Optional developer context
        
    Returns:
        List of ChatMessage objects
    """
    messages = [ChatMessage(role="system", content=system_prompt)]
    
    if developer_prompt:
        messages.append(ChatMessage(role="system", content=f"Developer Context: {developer_prompt}"))
    
    messages.append(ChatMessage(role="user", content=user_prompt))
    
    return messages

# Example usage and testing
if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Test the client
    try:
        client = get_openrouter_client()
        
        # Test connection
        if client.test_connection():
            print("✅ OpenRouter connection successful")
        else:
            print("❌ OpenRouter connection failed")
            
        # Test chat completion
        messages = create_chat_messages(
            system_prompt="You are a helpful AI assistant.",
            user_prompt="What is 2+2?"
        )
        
        response = client.chat_completion(messages, temperature=0.1, max_tokens=50)
        print(f"Test response: {response.content}")
        
    except Exception as e:
        print(f"Error testing OpenRouter client: {e}")
