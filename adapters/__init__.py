"""
LLM Adapters package for AI Shark Tank.

Provides abstraction layer for different LLM providers including
OpenRouter and local mock implementations.
"""

import os
from typing import Optional, Dict, List, Any

from .llm_openrouter import OpenRouterClient, get_openrouter_client
from .llm_local_mock import LocalMockClient, get_mock_client

def get_llm_client(use_mock: bool = None) -> Any:
    """
    Get appropriate LLM client based on configuration.
    
    Args:
        use_mock: Force mock mode if True, force real if False, auto-detect if None
        
    Returns:
        LLM client instance (OpenRouter or Mock)
    """
    if use_mock is None:
        # Check for force mock mode first
        force_mock = os.getenv("FORCE_MOCK_MODE", "false").lower() == "true"
        if force_mock:
            use_mock = True
        else:
            # Auto-detect based on environment
            api_key = os.getenv("OPENROUTER_API_KEY")
            debug_mode = os.getenv("DEBUG", "false").lower() == "true"
            use_mock = not api_key or debug_mode
    
    if use_mock:
        return get_mock_client(deterministic=True, response_delay=0.5)
    else:
        return get_openrouter_client()

def chat_with_llm(
    prompt_blocks: List[Dict[str, str]], 
    temperature: float = 0.8,
    max_tokens: int = 2000,
    use_mock: bool = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Unified chat interface for all LLM providers.
    
    Args:
        prompt_blocks: List of {"role": "system/user/assistant", "content": "..."}
        temperature: Sampling temperature
        max_tokens: Maximum tokens to generate
        use_mock: Whether to use mock client
        **kwargs: Additional provider-specific arguments
        
    Returns:
        Dict with response content and metadata
    """
    client = get_llm_client(use_mock=use_mock)
    
    return client.chat(
        prompt_blocks=prompt_blocks,
        temperature=temperature,
        max_tokens=max_tokens,
        **kwargs
    )

# Convenience functions for common patterns
def create_system_user_prompt(system_content: str, user_content: str) -> List[Dict[str, str]]:
    """Create standard system + user prompt structure"""
    return [
        {"role": "system", "content": system_content},
        {"role": "user", "content": user_content}
    ]

def create_shark_prompt(
    persona_system: str,
    developer_prompt: str,
    user_context: str,
    round_type: str = "initial"
) -> List[Dict[str, str]]:
    """Create shark-specific prompt structure"""
    return [
        {"role": "system", "content": persona_system},
        {"role": "system", "content": f"Developer Instructions: {developer_prompt}"},
        {"role": "user", "content": f"Round: {round_type}\n\n{user_context}"}
    ]

__all__ = [
    "OpenRouterClient",
    "LocalMockClient", 
    "get_llm_client",
    "get_openrouter_client",
    "get_mock_client",
    "chat_with_llm",
    "create_system_user_prompt",
    "create_shark_prompt"
]
