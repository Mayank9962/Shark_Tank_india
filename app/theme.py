"""
Theme and styling configuration for AI Shark Tank Streamlit app.
Defines colors, shark mappings, and UI styling.
"""

from typing import Dict, Any
import streamlit as st

# Shark color mappings for consistent UI
SHARK_COLORS = {
    "aman": "#FF6B6B",      # Red - energetic, brand-focused
    "peyush": "#4ECDC4",    # Teal - customer-focused, calm
    "namita": "#45B7D1",    # Blue - trust, healthcare
    "vineeta": "#96CEB4",   # Green - growth, consumer
    "anupam": "#FFEAA7",    # Yellow - platform, tech
    "ashneer": "#DDA0DD"    # Purple - fintech, direct
}

# Shark display information
SHARK_INFO = {
    "aman": {
        "name": "Aman Gupta",
        "company": "boAt",
        "expertise": "Brand Building & Marketing",
        "emoji": "🎯",
        "color": SHARK_COLORS["aman"]
    },
    "peyush": {
        "name": "Peyush Bansal", 
        "company": "Lenskart",
        "expertise": "Operations & Customer Experience",
        "emoji": "👓",
        "color": SHARK_COLORS["peyush"]
    },
    "namita": {
        "name": "Namita Thapar",
        "company": "Emcure Pharma", 
        "expertise": "Healthcare & Compliance",
        "emoji": "🏥",
        "color": SHARK_COLORS["namita"]
    },
    "vineeta": {
        "name": "Vineeta Singh",
        "company": "SUGAR Cosmetics",
        "expertise": "Consumer Products & PMF",
        "emoji": "💄", 
        "color": SHARK_COLORS["vineeta"]
    },
    "anupam": {
        "name": "Anupam Mittal",
        "company": "Shaadi.com",
        "expertise": "Platforms & Network Effects",
        "emoji": "🌐",
        "color": SHARK_COLORS["anupam"]
    },
    "ashneer": {
        "name": "Ashneer Grover",
        "company": "ex-BharatPe", 
        "expertise": "Fintech & Profitability",
        "emoji": "💰",
        "color": SHARK_COLORS["ashneer"]
    }
}

# Business category colors
CATEGORY_COLORS = {
    "saas": "#3498db",
    "marketplace": "#e74c3c", 
    "d2c": "#2ecc71",
    "health": "#f39c12",
    "fintech": "#9b59b6",
    "food": "#e67e22",
    "mobility": "#1abc9c",
    "other": "#95a5a6"
}

# UI styling functions
def apply_custom_css():
    """Apply custom CSS styling to the Streamlit app"""
    
    st.markdown("""
    <style>
    /* Main app styling */
    .main > div {
        padding-top: 2rem;
    }
    
    /* Shark card styling */
    .shark-card {
        background: white;
        padding: 1rem;
        border-radius: 10px;
        border-left: 4px solid;
        margin: 0.5rem 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    
    /* Transcript styling */
    .transcript-entry {
        margin: 1rem 0;
        padding: 1rem;
        border-radius: 8px;
        border-left: 3px solid;
    }
    
    .transcript-speaker {
        font-weight: bold;
        margin-bottom: 0.5rem;
    }
    
    .transcript-content {
        line-height: 1.6;
    }
    
    /* Deal outcome styling */
    .deal-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1.5rem;
        border-radius: 15px;
        margin: 1rem 0;
    }
    
    .deal-amount {
        font-size: 2rem;
        font-weight: bold;
        margin: 0.5rem 0;
    }
    
    /* Score styling */
    .score-container {
        background: #f8f9fa;
        padding: 1rem;
        border-radius: 10px;
        margin: 0.5rem 0;
    }
    
    .score-label {
        font-weight: 600;
        color: #495057;
    }
    
    /* Button styling */
    .stButton > button {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        border-radius: 25px;
        padding: 0.5rem 2rem;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(0,0,0,0.2);
    }
    
    /* Warning/error styling */
    .warning-box {
        background: #fff3cd;
        border: 1px solid #ffeaa7;
        border-radius: 8px;
        padding: 1rem;
        margin: 1rem 0;
    }
    
    .error-box {
        background: #f8d7da;
        border: 1px solid #f5c6cb;
        border-radius: 8px;
        padding: 1rem;
        margin: 1rem 0;
    }
    
    /* Disclaimer styling */
    .disclaimer {
        background: #e9ecef;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #6c757d;
        font-size: 0.9rem;
        color: #495057;
        margin: 1rem 0;
    }
    
    /* Loading animation */
    .loading-spinner {
        display: flex;
        justify-content: center;
        align-items: center;
        height: 100px;
    }
    
    @keyframes spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
    }
    
    .spinner {
        border: 4px solid #f3f3f3;
        border-top: 4px solid #667eea;
        border-radius: 50%;
        width: 40px;
        height: 40px;
        animation: spin 1s linear infinite;
    }
    </style>
    """, unsafe_allow_html=True)

def get_shark_color(shark_id: str) -> str:
    """Get color for a specific shark"""
    return SHARK_COLORS.get(shark_id, "#95a5a6")

def get_category_color(category: str) -> str:
    """Get color for a business category"""
    return CATEGORY_COLORS.get(category.lower(), "#95a5a6")

def format_currency(amount: float, currency: str = "INR") -> str:
    """Format currency amount for display"""
    if amount >= 10_000_000:  # 1 Crore
        return f"₹{amount/10_000_000:.1f}Cr"
    elif amount >= 100_000:  # 1 Lakh
        return f"₹{amount/100_000:.1f}L"
    else:
        return f"₹{amount:,.0f}"

def create_shark_avatar(shark_id: str, size: int = 80) -> str:
    """Create shark avatar HTML with professional images"""
    
    # Professional business headshots (from Unsplash)
    shark_images = {
        "aman": "https://img.mensxp.com/media/content/2024/Feb/boatxaman_425409293_3780619328882227_4263618638843819877_n_65cf1a4291106.jpeg?w=720&h=1280&cc=1",
        "peyush": "https://akm-img-a-in.tosshub.com/indiatoday/images/story/202302/peyush-bansal-shark-tank-india-net-worth_6203b3d39e29c-three_four.jpg?VersionId=XpCpBIE1pgzpUBYWqMAI1_RJyoaA6CLA", 
        "namita": "https://upload.wikimedia.org/wikipedia/commons/thumb/c/ca/Namita_Thapar.jpg/500px-Namita_Thapar.jpg",
        "vineeta": "https://images.indianexpress.com/2023/01/vineeta-singh-shark-tank-india.jpg",
        "anupam": "https://www.financialexpress.com/wp-content/uploads/2024/09/anupam-mittal.jpg",
        "ashneer": "https://www.hindustantimes.com/ht-img/img/2023/07/19/1600x900/Ashneer_Grover_1645449990248_1689753876875.jpg"
    }
    
    shark = SHARK_INFO.get(shark_id, {})
    image_url = shark_images.get(shark_id, "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=150&h=150&fit=crop&crop=face")
    color = shark.get("color", "#95a5a6")
    
    return f"""
    <div style="
        width: {size}px;
        height: {size}px;
        border-radius: 50%;
        border: 3px solid {color};
        overflow: hidden;
        margin: 0 auto;
        box-shadow: 0 4px 8px rgba(0,0,0,0.1);
    ">
        <img src="{image_url}" 
             style="width: 100%; height: 100%; object-fit: cover;"
             alt="{shark.get('name', 'Shark')} Avatar"/>
    </div>
    """

def create_progress_bar(value: int, max_value: int = 10, color: str = "#667eea") -> str:
    """Create custom progress bar HTML"""
    percentage = (value / max_value) * 100
    
    return f"""
    <div style="
        width: 100%;
        height: 20px;
        background: #e9ecef;
        border-radius: 10px;
        overflow: hidden;
        margin: 0.5rem 0;
    ">
        <div style="
            width: {percentage}%;
            height: 100%;
            background: linear-gradient(90deg, {color} 0%, {color}88 100%);
            border-radius: 10px;
            transition: width 0.3s ease;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: bold;
            font-size: 12px;
        ">
            {value}/{max_value}
        </div>
    </div>
    """

def create_metric_card(title: str, value: str, delta: str = None, color: str = "#667eea") -> str:
    """Create metric display card"""
    delta_html = ""
    if delta:
        delta_color = "#28a745" if delta.startswith("+") else "#dc3545"
        delta_html = f'<div style="color: {delta_color}; font-size: 0.9rem; margin-top: 0.25rem;">{delta}</div>'
    
    return f"""
    <div style="
        background: white;
        padding: 1.5rem;
        border-radius: 12px;
        border-top: 4px solid {color};
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        text-align: center;
        margin: 0.5rem;
    ">
        <div style="color: #6c757d; font-size: 0.9rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;">
            {title}
        </div>
        <div style="color: #212529; font-size: 1.8rem; font-weight: bold; margin: 0.5rem 0;">
            {value}
        </div>
        {delta_html}
    </div>
    """

def create_timeline_step(step_number: int, title: str, description: str, is_active: bool = False, is_completed: bool = False) -> str:
    """Create timeline step for process visualization"""
    
    if is_completed:
        status_color = "#28a745"
        status_icon = "✓"
    elif is_active:
        status_color = "#667eea"
        status_icon = str(step_number)
    else:
        status_color = "#dee2e6"
        status_icon = str(step_number)
    
    return f"""
    <div style="
        display: flex;
        align-items: flex-start;
        margin: 1rem 0;
        opacity: {'1' if is_active or is_completed else '0.6'};
    ">
        <div style="
            width: 40px;
            height: 40px;
            border-radius: 50%;
            background: {status_color};
            color: white;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: bold;
            margin-right: 1rem;
            flex-shrink: 0;
        ">
            {status_icon}
        </div>
        <div style="flex-grow: 1;">
            <div style="font-weight: bold; color: #212529; margin-bottom: 0.25rem;">
                {title}
            </div>
            <div style="color: #6c757d; font-size: 0.9rem;">
                {description}
            </div>
        </div>
    </div>
    """

# Constants for UI
SAMPLE_PITCHES = [
    "AI-powered food delivery platform for college campuses with 15-minute delivery guarantee, targeting 50,000 students across 20 universities with ₹999 monthly subscription model.",
    
    "Sustainable fashion marketplace connecting eco-conscious consumers with verified green brands, featuring carbon footprint tracking and take-back programs for circular economy.",
    
    "B2B SaaS for inventory management in small retail stores with WhatsApp integration, serving 10,000+ kirana stores with ₹2000/month subscription and 40% cost reduction.",
    
    "Hyperlocal healthcare platform connecting patients with specialists for teleconsultation and home visits, covering tier-2 cities with 24/7 availability.",
    
    "EdTech platform for skill-based learning with industry mentorship, offering job guarantee programs for freshers in emerging technologies like AI/ML and blockchain."
]

BUSINESS_CATEGORIES = [
    "SaaS", "Marketplace", "D2C", "Health", "Fintech", 
    "Food", "Mobility", "EdTech", "AgriTech", "Other"
]

CUSTOMER_TYPES = ["B2C", "B2B", "B2B2C", "Mixed"]

PRICING_MODELS = ["Subscription", "One-time", "Freemium", "Commission", "Hybrid"]

ACQUISITION_CHANNELS = [
    "Paid advertising", "SEO/Content", "Social media", 
    "Referrals", "Partnerships", "Direct sales", "PR/Media"
]

# Utility functions for Streamlit components
def show_disclaimer():
    """Show legal disclaimer"""
    st.markdown("""
    <div class="disclaimer">
        <strong>⚠️ Important Disclaimer:</strong><br>
        This is an AI simulation for educational and entertainment purposes only. 
        It is not affiliated with, endorsed by, or representing any real individuals or brands mentioned. 
        Do not use outputs as financial advice. Persona approximations are for educational use only.
    </div>
    """, unsafe_allow_html=True)

def show_loading_spinner(message: str = "Processing..."):
    """Show loading spinner with message"""
    st.markdown(f"""
    <div class="loading-spinner">
        <div style="text-align: center;">
            <div class="spinner"></div>
            <div style="margin-top: 1rem; color: #667eea; font-weight: 600;">
                {message}
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

__all__ = [
    "SHARK_COLORS", "SHARK_INFO", "CATEGORY_COLORS",
    "apply_custom_css", "get_shark_color", "get_category_color",
    "format_currency", "create_shark_avatar", "create_progress_bar",
    "create_metric_card", "create_timeline_step",
    "SAMPLE_PITCHES", "BUSINESS_CATEGORIES", "CUSTOMER_TYPES",
    "PRICING_MODELS", "ACQUISITION_CHANNELS",
    "show_disclaimer", "show_loading_spinner"
]
