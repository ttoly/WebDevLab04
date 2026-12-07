# Lab 4: Agent page
# TODO: Rename this file to fit your page. Keep the number at the front.
#
# Your chatbot again, but now the agent can call your own Python functions as tools
# (see "Giving Your Agent Tools" on Canvas).
# It should:
#   - include at least 2 data-processing functions for your API, written by you, with type
#     hints and docstrings (the agent reads these to decide when to use each tool)
#   - include at least 2 extra tools, which you may build with help from AI. Base these tools
#     on the "cool things to do" in your Dream Project Plan (see "Building Tools for Your Plan" on Canvas)
#   - leave a comment on each tool, and any other code, that AI helped you write
#   - give your tools to a Pydantic AI Agent with tools=[...]
#   - use Streamlit's chat elements, remember the conversation, and use try/except
#   - show what the agent did: which tools it called, and a display of their results
#     (see "Displaying What the Agent Does" on Canvas)

import requests

API_URL = "https://atlanta.data.socrata.com/resource/jmke-icfi.json"


def _fetch_payments(url: str = API_URL) -> list[dict]:
    """Fetch the list of payment records from the API."""
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    data = response.json()

    if isinstance(data, dict) and "payments" in data:
        return data["payments"]
    return data


def get_vendor_spending(vendor_name: str) -> float:
    """Calculate and return the total amount paid to a specific vendor as a float."""
    payments = _fetch_payments()
    total: float = 0.0

    for payment in payments:
        payment_name = (payment.get("vendor_name") or "").lower().strip()
        if payment_name == vendor_name.lower().strip():
            total += float(payment["amount"])

    return total


def get_top_vendors(n: int) -> dict[str, float]:
    """Return the top N vendors with the highest total spending as a {vendor_name: total_amount} dictionary."""
    if n < 0:
        return {}
    payments = _fetch_payments()
    vendor_totals: dict[str, float] = {}

    for payment in payments:
        name = payment["vendor_name"]
        amount = float(payment["amount"])
        vendor_totals[name] = vendor_totals.get(name, 0.0) + amount

    top_items = sorted(
        vendor_totals.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:n]

    return dict(top_items)


# This tool was written with assistance from ChatGPT.

def compare_vendors(vendor1: str, vendor2: str) -> dict:
    """Compare the total recorded payments of two vendors."""

    amount1 = get_vendor_spending(vendor1)
    amount2 = get_vendor_spending(vendor2)

    if amount1 > amount2:
        higher_vendor = vendor1
    elif amount2 > amount1:
        higher_vendor = vendor2
    else:
        higher_vendor = "Equal"

    return {
        "vendor_1": vendor1,
        "vendor_1_spending": round(amount1, 2),
        "vendor_2": vendor2,
        "vendor_2_spending": round(amount2, 2),
        "difference": round(abs(amount1 - amount2), 2),
        "higher_spending_vendor": higher_vendor
    }

def simulate_budget_cut(
    vendor_name: str,
    reduction_percent: float
) -> dict:
    """Estimate hypothetical savings from reducing a vendor's payments."""

    if not 0 <= reduction_percent <= 100:
        return {
            "error": "Percentage must be between 0 and 100."
        }

    original = get_vendor_spending(vendor_name)
    savings = original * reduction_percent / 100
    remaining = original - savings

    return {
        "vendor": vendor_name,
        "original_spending": round(original, 2),
        "reduction_percent": reduction_percent,
        "estimated_savings": round(savings, 2),
        "remaining_spending": round(remaining, 2),
        "note": "Hypothetical estimate based on retrieved payment records."
    }

# Your agent goes here:

import asyncio
import streamlit as st
from pydantic_ai import Agent
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider
from pydantic_ai.messages import ToolCallPart, ToolReturnPart

st.title("Spending Chat Bot")
st.write("Ask questions about city budgets and municipal spending.")

# Store messages for display.
if "spending_messages" not in st.session_state:
    st.session_state.spending_messages = []

# Store Pydantic AI conversation history.
if "spending_history" not in st.session_state:
    st.session_state.spending_history = []


async def get_response(question, history, api_key):
    provider = GoogleProvider(api_key=api_key)
    model = GoogleModel("gemini-3.5-flash", provider=provider)

    agent = Agent(
        model,
        instructions=(
            "You are Spending Chat Bot for Atlanta Ledger. "
            "Help users understand city budgets and municipal spending. "
            "Explain public revenue, taxes, spending categories, vendors, "
            "and government financial transparency. "
            "Use simple language and keep answers concise. "
            "Remember information from the conversation and use it "
            "when answering follow-up questions. "
            "Politely redirect unrelated questions toward city budgets. "
            "Never invent actual spending figures. "
            "Label hypothetical numbers clearly as examples."
        ),
        tools =[get_vendor_spending, get_top_vendors, compare_vendors, simulate_budget_cut]
    )

    async with agent:
        result = await agent.run(
            question,
            message_history=history,
        )

    return result


# Show the conversation when the page reruns.
for message in st.session_state.spending_messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])


question = st.chat_input("What would you like to know about city budgets?")

if question:
    with st.chat_message("user"):
        st.write(question)

    st.session_state.spending_messages.append(
        {"role": "user", "content": question}
    )

    with st.chat_message("assistant"):
        try:
            with st.spinner("Thinking..."):
                result = asyncio.run(
                    get_response(
                        question,
                        st.session_state.spending_history,
                        st.secrets["GOOGLE_API_KEY"],
                    )
                )

            answer = result.output
            st.write(answer)

            # Inspect the agent's messages
            # Extra Credit: Layouts and Containers
            # This section was written with assistance from ChatGPT.

            results_tab, steps_tab = st.tabs(
                ["Analysis Results", "Tool Steps"]
            )

            for message in result.new_messages():
                for part in message.parts:

                    if isinstance(part, ToolCallPart):
                        with steps_tab:
                            with st.expander(
                                part.tool_name, expanded=True
                            ):
                                st.write("Tool:", part.tool_name)
                                st.write("Arguments:", part.args)

                    elif isinstance(part, ToolReturnPart):
                        with results_tab:
                            with st.container(border=True):

                                content = part.content

                                st.subheader(
                                    part.tool_name.replace("_", " ").title()
                                )

                                # Display error messages
                                if isinstance(content, dict) and "error" in content:
                                    st.warning(content["error"])
                                    continue

                                # Vendor spending
                                if part.tool_name == "get_vendor_spending":

                                    st.metric(
                                        "Total Recorded Spending",
                                        f"${content:,.2f}"
                                    )

                                # Top vendors
                                elif part.tool_name == "get_top_vendors":

                                    if content:
                                        col1, col2 = st.columns(2)

                                        col1.metric(
                                            "Combined Spending",
                                            f"${sum(content.values()):,.2f}"
                                        )

                                        col2.metric(
                                            "Number of Vendors",
                                            len(content)
                                        )

                                        st.bar_chart(content)
                                        st.table(content)

                                    else:
                                        st.info("No vendor data found.")

                                # Vendor comparison
                                elif part.tool_name == "compare_vendors":

                                    col1, col2 = st.columns(2)

                                    col1.metric(
                                        content["vendor_1"],
                                        f'${content["vendor_1_spending"]:,.2f}'
                                    )

                                    col2.metric(
                                        content["vendor_2"],
                                        f'${content["vendor_2_spending"]:,.2f}'
                                    )

                                    st.metric(
                                        "Spending Difference",
                                        f'${content["difference"]:,.2f}'
                                    )

                                    st.bar_chart({
                                        content["vendor_1"]:
                                            content["vendor_1_spending"],
                                        content["vendor_2"]:
                                            content["vendor_2_spending"]
                                    })

                                    st.write(
                                        "Higher Spending Vendor:",
                                        content["higher_spending_vendor"]
                                    )

                                # Budget cut simulation
                                elif part.tool_name == "simulate_budget_cut":

                                    col1, col2, col3 = st.columns(3)

                                    col1.metric(
                                        "Original Spending",
                                        f'${content["original_spending"]:,.2f}'
                                    )

                                    col2.metric(
                                        "Estimated Savings",
                                        f'${content["estimated_savings"]:,.2f}'
                                    )

                                    col3.metric(
                                        "Remaining Spending",
                                        f'${content["remaining_spending"]:,.2f}'
                                    )

                                    st.progress(
                                        content["reduction_percent"] / 100
                                    )

                                    st.write(
                                        "Reduction Percentage:",
                                        f'{content["reduction_percent"]}%'
                                    )

                                    st.bar_chart({
                                        "Original":
                                            content["original_spending"],
                                        "Remaining":
                                            content["remaining_spending"],
                                        "Savings":
                                            content["estimated_savings"]
                                    })

                                    st.caption(content["note"])

                                else:
                                    st.write(content)

                                with st.expander("View Raw Data"):
                                    st.write(content)

            st.session_state.spending_history = result.all_messages()
            st.session_state.spending_messages.append(
                {"role": "assistant", "content": answer}
            )

        except Exception as error:
            print(type(error).__name__, str(error))
            st.error(
                "Unable to generate a response. "
                "Check the terminal for details."
            )