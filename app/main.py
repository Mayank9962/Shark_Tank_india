"""
Main Streamlit application for AI Shark Tank.
Entry point for the web interface.
"""

import streamlit as st
import sys
import os
from pathlib import Path
import time
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add project root to path for imports
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.orchestrator import run_pitch_pipeline
from app.ui import (
    render_input_form, render_evaluation_progress, render_transcript,
    render_offers_table, render_deal_summary, render_scores,
    render_error_messages, render_debug_info
)
from app.theme import apply_custom_css, show_disclaimer, show_loading_spinner

# Configure Streamlit page
st.set_page_config(
    page_title="AI Shark Tank (India)",
    page_icon="🦈",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        'Get Help': 'https://github.com/your-repo/ai-shark-tank',
        'Report a bug': 'https://github.com/your-repo/ai-shark-tank/issues',
        'About': "AI Shark Tank - Educational business pitch simulator"
    }
)

def initialize_session_state():
    """Initialize session state variables"""
    if 'evaluation_started' not in st.session_state:
        st.session_state.evaluation_started = False
    if 'pipeline_result' not in st.session_state:
        st.session_state.pipeline_result = None
    if 'current_step' not in st.session_state:
        st.session_state.current_step = 0
    if 'debug_mode' not in st.session_state:
        st.session_state.debug_mode = False

def render_sidebar():
    """Render sidebar with additional options and information"""
    
    with st.sidebar:
        # Use a professional header image
        st.image("https://images.unsplash.com/photo-1560472355-536de3962603?w=800&h=400&fit=crop&crop=center", 
                 caption="AI Shark Tank - Where Innovation Meets Investment")
        
        st.markdown("### 🦈 About the Sharks")
        
        from app.theme import SHARK_INFO, create_shark_avatar
        
        for shark_id, info in SHARK_INFO.items():
            with st.expander(f"{info['emoji']} {info['name']}"):
                st.markdown(create_shark_avatar(shark_id, 120), unsafe_allow_html=True)
                st.write(f"**Company:** {info['company']}")
                st.write(f"**Expertise:** {info['expertise']}")
        
        st.markdown("---")
        
        # Settings
        st.markdown("### ⚙️ Settings")
        
        # Debug mode toggle
        debug_mode = st.checkbox(
            "Debug Mode",
            value=st.session_state.debug_mode,
            help="Show technical details and raw pipeline data"
        )
        st.session_state.debug_mode = debug_mode
        
        # Mock mode toggle
        use_mock = st.checkbox(
            "Offline Mode",
            value=False,
            help="Use mock responses for testing without API calls"
        )
        st.session_state.use_mock = use_mock
        
        if use_mock:
            st.info("Running in offline mode with mock responses")
        
        # Clear session
        if st.button("🔄 Reset Session"):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()
        
        st.markdown("---")
        
        # Information
        st.markdown("### ℹ️ How it Works")
        st.markdown("""
        1. **Describe** your business idea
        2. **Choose** evaluation mode
        3. **Watch** sharks analyze your pitch
        4. **Review** investment offers
        5. **Download** detailed report
        """)
        
        st.markdown("### 📚 Tips for Better Results")
        st.markdown("""
        - Include specific numbers and metrics
        - Mention your target market clearly
        - Explain your revenue model
        - Address competition honestly
        - Use the advanced options for details
        """)

def run_evaluation(pitch_text: str, structured_fields: dict, mode: str):
    """Run the pitch evaluation pipeline"""
    
    if not pitch_text.strip():
        st.error("Please enter a business idea description before submitting.")
        return
    
    if len(pitch_text.strip()) < 50:
        st.warning("Your pitch seems quite short. Consider adding more details for better evaluation.")
    
    # Set evaluation state
    st.session_state.evaluation_started = True
    st.session_state.current_step = 0
    
    # Show progress
    progress_placeholder = st.empty()
    results_placeholder = st.empty()
    
    try:
        with progress_placeholder.container():
            st.markdown("### 🔄 Evaluation in Progress")
            render_evaluation_progress(0)
            show_loading_spinner("Analyzing your pitch...")
        
        # Simulate progress updates
        for step in range(1, 6):
            time.sleep(1)  # Brief pause for UI
            st.session_state.current_step = step
            with progress_placeholder.container():
                st.markdown("### 🔄 Evaluation in Progress")
                render_evaluation_progress(step)
                
                step_messages = [
                    "Analyzing pitch structure...",
                    "Gathering shark reactions...", 
                    "Processing deep dive questions...",
                    "Facilitating shark discussions...",
                    "Generating investment decisions...",
                    "Synthesizing final recommendations..."
                ]
                
                show_loading_spinner(step_messages[step-1])
        
        # Run actual pipeline
        pipeline_result = run_pitch_pipeline(
            pitch_text=pitch_text,
            structured_fields=structured_fields,
            mode=mode,
            use_mock=st.session_state.get('use_mock', False)
        )
        
        # Store results
        st.session_state.pipeline_result = pipeline_result
        st.session_state.evaluation_started = False
        
        # Clear progress and show results
        progress_placeholder.empty()
        
        with results_placeholder.container():
            display_results(pipeline_result)
    
    except Exception as e:
        st.session_state.evaluation_started = False
        progress_placeholder.empty()
        
        with results_placeholder.container():
            st.error(f"Evaluation failed: {str(e)}")
            st.info("Please try again or contact support if the issue persists.")

def display_results(pipeline_result: dict):
    """Display the evaluation results"""
    
    st.markdown("---")
    st.markdown("# 📊 Evaluation Results")
    
    # Check for errors first
    if pipeline_result.get('errors'):
        render_error_messages(pipeline_result['errors'])
    
    # Success indicator
    if pipeline_result.get('success'):
        st.success("✅ Evaluation completed successfully!")
    else:
        st.warning("⚠️ Evaluation completed with some issues.")
    
    # Create tabs for different result sections
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📝 Transcript", "💰 Offers", "🤝 Final Deal", 
        "📊 Scores", "📄 Export"
    ])
    
    with tab1:
        if pipeline_result.get('transcript'):
            render_transcript(pipeline_result['transcript'])
        else:
            st.warning("No transcript available")
    
    with tab2:
        if pipeline_result.get('offers'):
            render_offers_table(pipeline_result['offers'])
        else:
            st.warning("No offers available")
    
    with tab3:
        if pipeline_result.get('deal_summary'):
            render_deal_summary(pipeline_result['deal_summary'])
        else:
            st.warning("No deal summary available")
    
    with tab4:
        if pipeline_result.get('scores'):
            render_scores(pipeline_result['scores'])
        else:
            st.warning("No scores available")
    
    with tab5:
        render_export_options(pipeline_result)
    
    # Debug information
    if st.session_state.get('debug_mode'):
        st.markdown("---")
        render_debug_info(pipeline_result)

def render_export_options(pipeline_result: dict):
    """Render export options for the results"""
    
    st.markdown("### 📄 Export Your Results")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("#### 📊 Summary Report")
        st.write("Download a comprehensive PDF report with all evaluation details.")
        
        if st.button("📥 Download PDF Report", type="secondary"):
            # TODO: Implement PDF generation
            st.info("PDF generation will be implemented in the next step")
    
    with col2:
        st.markdown("#### 📋 Raw Data")
        st.write("Download the raw evaluation data in JSON format.")
        
        if st.button("📥 Download JSON Data", type="secondary"):
            import json
            json_data = json.dumps(pipeline_result, indent=2, default=str)
            st.download_button(
                label="Save JSON File",
                data=json_data,
                file_name="shark_tank_evaluation.json",
                mime="application/json"
            )
    
    # Quick stats
    st.markdown("#### 📈 Quick Stats")
    
    if pipeline_result.get('offers'):
        offers = pipeline_result['offers']
        investing_offers = [o for o in offers if o.get('decision') == 'invest']
        
        col_stat1, col_stat2, col_stat3 = st.columns(3)
        
        with col_stat1:
            st.metric("Sharks Participated", len(offers))
        
        with col_stat2:
            st.metric("Investment Offers", len(investing_offers))
        
        with col_stat3:
            total_investment = sum(o.get('amount_inr', 0) for o in investing_offers)
            from app.theme import format_currency
            st.metric("Total Investment Offered", format_currency(total_investment))
    
    # Evaluation duration
    duration = pipeline_result.get('total_duration', 0)
    st.metric("Evaluation Time", f"{duration:.1f} seconds")

def main():
    """Main application function"""
    
    # Initialize
    initialize_session_state()
    apply_custom_css()
    
    # Header
    st.title("🦈 AI Shark Tank (India)")
    st.markdown("**Get realistic feedback from AI-powered investor personas**")
    
    # Disclaimer
    show_disclaimer()
    
    # Sidebar
    render_sidebar()
    
    # Main content
    if not st.session_state.evaluation_started and not st.session_state.pipeline_result:
        # Input phase
        pitch_text, structured_fields, mode = render_input_form()
        
        # Submit button
        if st.button("🚀 Pitch to the Sharks!", 
                    type="primary", 
                    disabled=not pitch_text.strip()):
            run_evaluation(pitch_text, structured_fields, mode)
    
    elif st.session_state.evaluation_started:
        # Evaluation in progress - handled in run_evaluation
        pass
    
    else:
        # Results phase
        if st.session_state.pipeline_result:
            display_results(st.session_state.pipeline_result)
            
            # Option to start new evaluation
            st.markdown("---")
            if st.button("🔄 Evaluate Another Idea", type="secondary"):
                st.session_state.pipeline_result = None
                st.session_state.evaluation_started = False
                st.rerun()

if __name__ == "__main__":
    main()
