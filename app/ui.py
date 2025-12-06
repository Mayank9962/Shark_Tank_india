"""
UI components for AI Shark Tank Streamlit app.
Contains reusable components for input forms, transcript display, and results.
"""

import streamlit as st
from typing import Dict, Any, List, Optional
import pandas as pd

from .theme import (
    SHARK_INFO, get_shark_color, format_currency, create_shark_avatar,
    create_progress_bar, create_metric_card, create_timeline_step,
    SAMPLE_PITCHES, BUSINESS_CATEGORIES, CUSTOMER_TYPES, 
    PRICING_MODELS, ACQUISITION_CHANNELS
)

def render_input_form() -> tuple[str, Dict[str, Any], str]:
    """
    Render the input form for pitch submission.
    
    Returns:
        Tuple of (pitch_text, structured_fields, mode)
    """
    
    st.header("🦈 Pitch Your Idea to the Sharks")
    
    # Main pitch input
    pitch_text = st.text_area(
        "Describe your business idea",
        height=150,
        placeholder="Tell us about your business idea, target market, revenue model, and what makes it unique...",
        help="Provide a detailed description of your business. The more information you give, the better the sharks can evaluate your idea."
    )
    
    # Sample pitches
    with st.expander("📝 Need inspiration? Try these sample pitches"):
        for i, sample in enumerate(SAMPLE_PITCHES):
            if st.button(f"Use Sample {i+1}", key=f"sample_{i}"):
                st.session_state.sample_pitch = sample
                st.rerun()
    
    # Use sample pitch if selected
    if 'sample_pitch' in st.session_state:
        pitch_text = st.session_state.sample_pitch
        del st.session_state.sample_pitch
    
    # Advanced options
    with st.expander("⚙️ Advanced Options (Optional)"):
        col1, col2 = st.columns(2)
        
        with col1:
            category = st.selectbox(
                "Business Category",
                [""] + BUSINESS_CATEGORIES,
                help="Select the category that best describes your business"
            )
            
            customer_type = st.selectbox(
                "Customer Type", 
                [""] + CUSTOMER_TYPES,
                help="Who are your primary customers?"
            )
            
            pricing_model = st.selectbox(
                "Pricing Model",
                [""] + PRICING_MODELS,
                help="How do you charge customers?"
            )
            
            geography = st.selectbox(
                "Geographic Focus",
                ["", "India", "Global", "India (Tier-1)", "India (Tier-2/3)", "Asia", "Other"]
            )
        
        with col2:
            price_point = st.number_input(
                "Price Point (₹)",
                min_value=0,
                value=0,
                step=100,
                help="Average price per customer/transaction"
            )
            
            users = st.number_input(
                "Current Users/Customers",
                min_value=0,
                value=0,
                step=100,
                help="Number of current users or customers"
            )
            
            revenue_monthly = st.number_input(
                "Monthly Revenue (₹)",
                min_value=0,
                value=0,
                step=10000,
                help="Current monthly revenue"
            )
            
            growth_rate = st.number_input(
                "Monthly Growth Rate (%)",
                min_value=0.0,
                max_value=100.0,
                value=0.0,
                step=1.0,
                help="Month-over-month growth percentage"
            )
        
        # Acquisition channels
        acquisition_channels = st.multiselect(
            "Customer Acquisition Channels",
            ACQUISITION_CHANNELS,
            help="How do you acquire customers?"
        )
        
        # Competitors
        competitors = st.text_input(
            "Main Competitors",
            placeholder="List your main competitors separated by commas",
            help="Who are your main competitors?"
        )
        
        # Funding ask
        col3, col4 = st.columns(2)
        with col3:
            ask_amount = st.number_input(
                "Funding Ask (₹)",
                min_value=0,
                value=0,
                step=100000,
                help="How much funding are you seeking?"
            )
        
        with col4:
            ask_equity = st.number_input(
                "Equity Offered (%)",
                min_value=0.0,
                max_value=100.0,
                value=0.0,
                step=0.5,
                help="What percentage of equity are you offering?"
            )
    
    # Mode selection
    st.subheader("🎭 Evaluation Mode")
    col_mode1, col_mode2 = st.columns(2)
    
    with col_mode1:
        serious_selected = st.button(
            "🎯 Serious Mode",
            help="Professional, respectful evaluation focusing on business fundamentals"
        )
    
    with col_mode2:
        roast_selected = st.button(
            "🔥 Roast Mode", 
            help="Witty, TV-style commentary with sharp business critique (but respectful)"
        )
    
    # Determine mode
    mode = "serious"  # default
    if roast_selected:
        mode = "roast"
    elif serious_selected:
        mode = "serious"
    
    # Structure the advanced fields
    structured_fields = {}
    if category:
        structured_fields["category"] = category
    if customer_type:
        structured_fields["customer_type"] = customer_type
    if pricing_model:
        structured_fields["pricing_model"] = pricing_model
    if geography:
        structured_fields["geography"] = geography
    if price_point > 0:
        structured_fields["price_point"] = price_point
    if users > 0:
        structured_fields["users"] = users
    if revenue_monthly > 0:
        structured_fields["revenue_monthly"] = revenue_monthly
    if growth_rate > 0:
        structured_fields["growth_rate_monthly"] = growth_rate / 100
    if acquisition_channels:
        structured_fields["acquisition_channels"] = acquisition_channels
    if competitors:
        structured_fields["competitors"] = [c.strip() for c in competitors.split(",")]
    if ask_amount > 0:
        structured_fields["ask_amount"] = ask_amount
    if ask_equity > 0:
        structured_fields["ask_equity"] = ask_equity
    
    return pitch_text, structured_fields, mode

def render_evaluation_progress(current_step: int = 0) -> None:
    """
    Render evaluation progress timeline.
    
    Args:
        current_step: Current step in the process (0-based)
    """
    
    steps = [
        ("Pitch Analysis", "Analyzing your business idea and structuring information"),
        ("Initial Reactions", "Sharks providing first impressions and gut feelings"),
        ("Deep Dive", "Sharks asking probing questions about your business"),
        ("Cross-Talk", "Sharks discussing and debating among themselves"),
        ("Investment Decisions", "Sharks making final investment offers"),
        ("Deal Synthesis", "Combining offers and recommendations")
    ]
    
    st.subheader("📈 Evaluation Progress")
    
    timeline_html = ""
    for i, (title, description) in enumerate(steps):
        is_completed = i < current_step
        is_active = i == current_step
        timeline_html += create_timeline_step(i+1, title, description, is_active, is_completed)
    
    st.markdown(timeline_html, unsafe_allow_html=True)

def render_transcript(transcript_data: Dict[str, Any]) -> None:
    """
    Render the conversation transcript.
    
    Args:
        transcript_data: Transcript data from pipeline
    """
    
    if not transcript_data or not transcript_data.get("entries"):
        st.warning("No transcript available")
        return
    
    st.subheader("💬 Shark Tank Transcript")
    
    # Summary
    if transcript_data.get("summary"):
        st.info(f"**Summary:** {transcript_data['summary']}")
    
    # Key moments
    if transcript_data.get("key_moments"):
        with st.expander("🔥 Key Moments"):
            for moment in transcript_data["key_moments"]:
                st.write(f"• {moment}")
    
    # Transcript entries
    entries = transcript_data.get("entries", [])
    
    # Group entries by round
    current_round = None
    
    for entry in entries:
        speaker = entry.get("speaker", "Unknown")
        content = entry.get("content", "")
        round_type = entry.get("round_type", "")
        metadata = entry.get("metadata", {})
        
        # Round headers
        if metadata.get("type") == "round_header":
            st.markdown(f"### {content.strip()}")
            current_round = round_type
            continue
        
        # System messages
        if speaker == "System":
            if metadata.get("type") == "final_outcome":
                st.markdown("---")
                st.markdown(content)
            else:
                st.caption(content)
            continue
        
        # Shark responses
        if speaker in SHARK_INFO or any(info.get("name", "") in speaker for info in SHARK_INFO.values()):
            # Find shark ID
            shark_id = None
            for sid, info in SHARK_INFO.items():
                if info["name"] in speaker:
                    shark_id = sid
                    break
            
            if shark_id:
                color = get_shark_color(shark_id)
                shark_info = SHARK_INFO[shark_id]
                
                # Create shark response card
                st.markdown(f"""
                <div class="transcript-entry" style="border-left-color: {color}; background-color: {color}10;">
                    <div class="transcript-speaker" style="color: {color};">
                        {shark_info['emoji']} {shark_info['name']} ({shark_info['company']})
                    </div>
                    <div class="transcript-content">
                        {content}
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.write(f"**{speaker}:** {content}")
        else:
            # Founder or other speaker
            st.write(f"**{speaker}:** {content}")

def render_offers_table(offers_data: List[Dict[str, Any]]) -> None:
    """
    Render the investment offers table.
    
    Args:
        offers_data: List of offer dictionaries
    """
    
    if not offers_data:
        st.warning("No investment offers available")
        return
    
    st.subheader("💰 Investment Offers")
    
    # Prepare data for table
    table_data = []
    
    for offer in offers_data:
        shark_id = offer.get("shark_id", "")
        decision = offer.get("decision", "out")
        
        # Get shark info
        shark_info = SHARK_INFO.get(shark_id, {"name": shark_id, "emoji": "🦈"})
        
        row = {
            "Shark": f"{shark_info['emoji']} {shark_info['name']}",
            "Decision": "✅ INVEST" if decision == "invest" else "❌ OUT",
            "Amount": "",
            "Equity": "",
            "Valuation": "",
            "Reasoning": offer.get("reasoning", "")[:100] + "..." if len(offer.get("reasoning", "")) > 100 else offer.get("reasoning", "")
        }
        
        if decision == "invest":
            amount = offer.get("amount_inr", 0)
            equity = offer.get("equity_percentage", 0)
            valuation = offer.get("valuation_post_money", 0)
            
            row["Amount"] = format_currency(amount) if amount else "-"
            row["Equity"] = f"{equity:.1f}%" if equity else "-"
            row["Valuation"] = format_currency(valuation) if valuation else "-"
        
        table_data.append(row)
    
    # Display table
    df = pd.DataFrame(table_data)
    st.dataframe(df, hide_index=True)
    
    # Investment summary
    investing_offers = [o for o in offers_data if o.get("decision") == "invest"]
    
    if investing_offers:
        total_amount = sum(o.get("amount_inr", 0) for o in investing_offers)
        total_equity = sum(o.get("equity_percentage", 0) for o in investing_offers)
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric(
                "Total Investment Offered",
                format_currency(total_amount),
                f"{len(investing_offers)} sharks interested"
            )
        
        with col2:
            st.metric(
                "Total Equity Requested", 
                f"{total_equity:.1f}%",
                f"Avg: {total_equity/len(investing_offers):.1f}% per shark"
            )
        
        with col3:
            avg_valuation = sum(o.get("valuation_post_money", 0) for o in investing_offers) / len(investing_offers)
            st.metric(
                "Average Valuation",
                format_currency(avg_valuation),
                f"Range varies by shark"
            )

def render_deal_summary(deal_data: Dict[str, Any]) -> None:
    """
    Render the final deal summary.
    
    Args:
        deal_data: Deal summary data
    """
    
    if not deal_data:
        st.warning("No deal summary available")
        return
    
    st.subheader("🤝 Final Deal Recommendation")
    
    deal_type = deal_data.get("deal_type", "no_deal")
    
    if deal_type == "solo":
        # Solo deal
        participating_sharks = deal_data.get("participating_sharks", [])
        amount = deal_data.get("total_amount_inr", 0)
        equity = deal_data.get("total_equity_percentage", 0)
        valuation = deal_data.get("implied_valuation", 0)
        
        if participating_sharks:
            shark_id = participating_sharks[0]
            shark_info = SHARK_INFO.get(shark_id, {"name": shark_id, "emoji": "🦈"})
            
            st.success(f"🎉 **DEAL AVAILABLE** with {shark_info['emoji']} {shark_info['name']}")
            
            # Deal metrics
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Investment Amount", format_currency(amount))
            with col2:
                st.metric("Equity", f"{equity:.1f}%")
            with col3:
                st.metric("Valuation", format_currency(valuation))
    
    elif deal_type == "joint":
        # Joint deal
        participating_sharks = deal_data.get("participating_sharks", [])
        amount = deal_data.get("total_amount_inr", 0)
        equity = deal_data.get("total_equity_percentage", 0)
        
        shark_names = []
        for shark_id in participating_sharks:
            shark_info = SHARK_INFO.get(shark_id, {"name": shark_id, "emoji": "🦈"})
            shark_names.append(f"{shark_info['emoji']} {shark_info['name']}")
        
        st.success(f"🎉 **JOINT DEAL AVAILABLE** with {' & '.join(shark_names)}")
        
        # Deal metrics
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Total Investment", format_currency(amount))
        with col2:
            st.metric("Total Equity", f"{equity:.1f}%")
        
        # Individual contributions
        joint_offer = deal_data.get("joint_offer", {})
        contributions = joint_offer.get("individual_contributions", {})
        
        if contributions:
            st.write("**Individual Contributions:**")
            for shark_id, contrib in contributions.items():
                shark_info = SHARK_INFO.get(shark_id, {"name": shark_id, "emoji": "🦈"})
                contrib_amount = contrib.get("amount", 0)
                contrib_equity = contrib.get("equity", 0)
                st.write(f"• {shark_info['emoji']} {shark_info['name']}: {format_currency(contrib_amount)} for {contrib_equity:.1f}%")
        
        # Synergies
        synergies = joint_offer.get("synergies", [])
        if synergies:
            st.write("**Key Synergies:**")
            for synergy in synergies:
                st.write(f"• {synergy}")
    
    else:
        # No deal
        st.error("❌ **NO DEAL** - Sharks passed on this opportunity")
    
    # Rationale and recommendations
    rationale = deal_data.get("rationale", "")
    if rationale:
        st.write(f"**Rationale:** {rationale}")
    
    recommendations = deal_data.get("recommendations", [])
    if recommendations:
        st.write("**Recommendations:**")
        for rec in recommendations:
            st.write(f"• {rec}")

def render_scores(scores_data: Dict[str, Any]) -> None:
    """
    Render the business evaluation scores.
    
    Args:
        scores_data: Scores data from pipeline
    """
    
    if not scores_data:
        st.warning("No scores available")
        return
    
    st.subheader("📊 Business Evaluation Scores")
    
    # Overall score
    overall_score = scores_data.get("overall_score", 5.0)
    confidence = scores_data.get("confidence", 0.5)
    
    st.metric(
        "Overall Score",
        f"{overall_score:.1f}/10",
        f"Confidence: {confidence:.0%}"
    )
    
    # Individual scores with progress bars
    score_categories = [
        ("scalability", "Scalability", "Growth and scaling potential"),
        ("profitability", "Profitability", "Path to sustainable profits"),
        ("market_fit", "Market Fit", "Product-market fit and demand"),
        ("brand_potential", "Brand Potential", "Brand building opportunity")
    ]
    
    col1, col2 = st.columns(2)
    
    for i, (key, title, description) in enumerate(score_categories):
        score = scores_data.get(key, 5)
        
        with col1 if i % 2 == 0 else col2:
            st.write(f"**{title}**")
            st.write(description)
            
            # Progress bar
            progress_html = create_progress_bar(
                score, 10, get_shark_color(["aman", "peyush", "namita", "vineeta"][i % 4])
            )
            st.markdown(progress_html, unsafe_allow_html=True)
            st.write("")  # Spacing
    
    # Detailed reasoning
    reasons = scores_data.get("reasons", [])
    if reasons:
        with st.expander("📝 Detailed Analysis"):
            for reason in reasons:
                st.write(f"• {reason}")
    
    # Shark impressions
    shark_impressions = scores_data.get("shark_impressions", {})
    if shark_impressions:
        with st.expander("🦈 Individual Shark Impressions"):
            for shark_id, impression in shark_impressions.items():
                shark_info = SHARK_INFO.get(shark_id, {"name": shark_id, "emoji": "🦈"})
                st.write(f"**{shark_info['emoji']} {shark_info['name']}:** {impression}")

def render_error_messages(errors: List[str]) -> None:
    """
    Render error messages if any occurred.
    
    Args:
        errors: List of error messages
    """
    
    if not errors:
        return
    
    st.subheader("⚠️ Issues Encountered")
    
    for error in errors:
        st.error(error)
    
    st.info("The evaluation continued with available data. Some results may be incomplete.")

def render_debug_info(pipeline_result: Dict[str, Any]) -> None:
    """
    Render debug information (only shown if debug mode enabled).
    
    Args:
        pipeline_result: Complete pipeline result
    """
    
    # Only show if debug is enabled
    if not st.session_state.get("debug_mode", False):
        return
    
    with st.expander("🔧 Debug Information"):
        st.write("**Pipeline Duration:**", f"{pipeline_result.get('total_duration', 0):.2f} seconds")
        st.write("**Success:**", pipeline_result.get('success', False))
        
        if pipeline_result.get('errors'):
            st.write("**Errors:**")
            for error in pipeline_result['errors']:
                st.code(error)
        
        # Show raw data
        if st.checkbox("Show Raw Pipeline Data"):
            st.json(pipeline_result)

__all__ = [
    "render_input_form",
    "render_evaluation_progress", 
    "render_transcript",
    "render_offers_table",
    "render_deal_summary",
    "render_scores",
    "render_error_messages",
    "render_debug_info"
]
