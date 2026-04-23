"""
Finance Guru - AI Analysis Module
Communicates with the OpenRouter API for transaction analysis.
"""
import json
import logging
import httpx

from .config import OPENROUTER_API_KEY, OPENROUTER_MODEL, OPENROUTER_BASE_URL, CATEGORIES

logger = logging.getLogger(__name__)

TIMEOUT = httpx.Timeout(60.0, connect=10.0)


async def call_openrouter(messages: list[dict], temperature: float = 0.1) -> str:
    """Sends a request to the OpenRouter API."""
    if not OPENROUTER_API_KEY:
        raise ValueError("OPENROUTER_API_KEY is not set!")

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.post(
            f"{OPENROUTER_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/finance-guru",
                "X-Title": "Finance Guru"
            },
            json={
                "model": OPENROUTER_MODEL,
                "messages": messages,
                "temperature": temperature,
                "response_format": {"type": "json_object"}
            }
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


async def identify_columns(raw_sample: str, headers: list[str]) -> dict:
    """
    Asks the AI to identify the columns of a bank CSV.
    Returns: {"date": "column_name", "description": "column_name", "amount": "column_name", ...}
    """
    categories_str = ", ".join(CATEGORIES)

    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert for German bank data. "
                "Analyze the CSV columns and identify what each column contains. "
                "Answer ONLY as JSON."
            )
        },
        {
            "role": "user",
            "content": (
                f"Here are the column headers of a bank CSV:\n"
                f"Columns: {headers}\n\n"
                f"Here are the first rows as an example:\n{raw_sample}\n\n"
                f"Please identify the following columns and return the EXACT column names:\n"
                f'{{"date": "Name of the date column",'
                f'"description": "Name of the description/subject column",'
                f'"amount": "Name of the amount column",'
                f'"recipient": "Name of the recipient column (or null)",'
                f'"balance": "Name of the balance column (or null)"}}'
            )
        }
    ]

    result = await call_openrouter(messages)
    try:
        return json.loads(result)
    except json.JSONDecodeError:
        logger.error(f"Could not parse columns response: {result}")
        return {}


async def categorize_transactions(transactions: list[dict], column_map: dict) -> list[dict]:
    """
    Categorizes transactions using AI.
    Processes in batches of max. 50 transactions.
    """
    date_col = column_map.get("date", "")
    desc_col = column_map.get("description", "")
    amount_col = column_map.get("amount", "")
    recipient_col = column_map.get("recipient")

    categories_str = ", ".join(CATEGORIES)
    all_categorized = []

    # Split into batches
    batch_size = 50
    for i in range(0, len(transactions), batch_size):
        batch = transactions[i:i + batch_size]

        # Prepare transactions for AI
        tx_lines = []
        for idx, tx in enumerate(batch):
            desc = tx.get(desc_col, '')
            amount = tx.get(amount_col, '')
            date = tx.get(date_col, '')
            recipient = tx.get(recipient_col, '') if recipient_col else ''

            line = f"{idx}: Date={date} | Description={desc}"
            if recipient:
                line += f" | Recipient={recipient}"
            line += f" | Amount={amount}"
            tx_lines.append(line)

        tx_text = "\n".join(tx_lines)

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a financial analyst. Categorize each transaction. "
                    f"Allowed categories: {categories_str}. "
                    "Answer as JSON with an array 'categories' where each element "
                    "contains the index number and the category."
                )
            },
            {
                "role": "user",
                "content": (
                    f"Categorize these transactions:\n\n{tx_text}\n\n"
                    f"Answer as JSON:\n"
                    f'{{"categories": [{{"index": 0, "category": "Category", "subcategory": "optional"}}, ...]}}'
                )
            }
        ]

        result = await call_openrouter(messages)
        try:
            parsed = json.loads(result)
            cat_list = parsed.get("categories", [])

            for cat_entry in cat_list:
                idx = cat_entry.get("index", 0)
                if 0 <= idx < len(batch):
                    batch[idx]["_category"] = cat_entry.get("category", "Other")
                    batch[idx]["_subcategory"] = cat_entry.get("subcategory", "")

        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Categorization error at batch {i}: {e}")
            for tx in batch:
                tx.setdefault("_category", "Other")
                tx.setdefault("_subcategory", "")

        all_categorized.extend(batch)

    return all_categorized


async def detect_anomalies(categorized: list[dict], column_map: dict, summary: dict) -> dict:
    """
    Detects anomalies and provides saving recommendations.
    """
    amount_col = column_map.get("amount", "")
    desc_col = column_map.get("description", "")

    # Create summary of categories
    cat_summary = {}
    subscriptions = []

    for tx in categorized:
        cat = tx.get("_category", "Other")
        desc = tx.get(desc_col, "")
        amount_str = tx.get(amount_col, "0")

        from .parser import clean_amount
        amount = clean_amount(amount_str) or 0

        if cat not in cat_summary:
            cat_summary[cat] = {"total": 0, "count": 0, "items": []}
        cat_summary[cat]["total"] += amount
        cat_summary[cat]["count"] += 1
        cat_summary[cat]["items"].append(desc[:50])

        # Detect subscriptions
        if cat == "Subscriptions":
            subscriptions.append({"name": desc[:40], "amount": amount})

    summary_text = json.dumps({
        "categories": {k: {"sum": round(v["total"], 2), "count": v["count"]}
                       for k, v in cat_summary.items()},
        "subscriptions": subscriptions,
        "total_expenses": round(summary.get("total_expenses", 0), 2),
        "total_income": round(summary.get("total_income", 0), 2)
    }, ensure_ascii=False, indent=2)

    messages = [
        {
            "role": "system",
            "content": (
                "You are a personal financial advisor. Analyze the expenses and find "
                "anomalies, duplicate subscriptions, and saving potential. Be concrete and helpful. "
                "Write in English. Answer as JSON."
            )
        },
        {
            "role": "user",
            "content": (
                f"Here is the summary of my finances:\n\n{summary_text}\n\n"
                f"Create an analysis as JSON:\n"
                f'{{"anomalies": ["Anomaly 1", ...],'
                f'"recommendations": ["Recommendation 1", ...],'
                f'"savings_potential": "Estimated monthly savings potential",'
                f'"financial_health": "good/medium/poor",'
                f'"summary_text": "Short summarizing paragraph about the financial situation"}}'
            )
        }
    ]

    result = await call_openrouter(messages, temperature=0.3)
    try:
        return json.loads(result)
    except json.JSONDecodeError:
        logger.error(f"Anomaly response not parsable: {result}")
        return {
            "anomalies": [],
            "recommendations": [],
            "savings_potential": "Not calculable",
            "financial_health": "medium",
            "summary_text": "Analysis could not be generated."
        }


async def analyze_transactions(transactions: list[dict], headers: list[str],
                                raw_sample: str, filename: str) -> dict:
    """
    Full analysis pipeline for a CSV file.
    """
    logger.info(f"Start analyzing {filename} ({len(transactions)} transactions)")

    # Step 1: Identify columns
    logger.info("Step 1: Identifying columns...")
    column_map = await identify_columns(raw_sample, headers)
    logger.info(f"Columns detected: {column_map}")

    if not column_map.get("amount") or not column_map.get("description"):
        raise ValueError(f"Could not identify mandatory columns: {column_map}")

    # Step 2: Parse amounts and create summary
    amount_col = column_map["amount"]
    from .parser import clean_amount

    total_income = 0
    total_expenses = 0
    for tx in transactions:
        amount = clean_amount(tx.get(amount_col, ""))
        if amount is not None:
            tx["_amount_parsed"] = amount
            if amount > 0:
                total_income += amount
            else:
                total_expenses += abs(amount)
        else:
            tx["_amount_parsed"] = 0

    summary = {
        "total_income": round(total_income, 2),
        "total_expenses": round(total_expenses, 2),
        "net": round(total_income - total_expenses, 2),
        "transaction_count": len(transactions)
    }

    # Step 3: Categorize
    logger.info("Step 2: Categorizing transactions...")
    categorized = await categorize_transactions(transactions, column_map)

    # Step 4: Anomalies and recommendations
    logger.info("Step 3: Detecting anomalies...")
    insights = await detect_anomalies(categorized, column_map, summary)

    # Step 5: Create categories statistics
    categories_stats = {}
    for tx in categorized:
        cat = tx.get("_category", "Other")
        amount = tx.get("_amount_parsed", 0)
        if cat not in categories_stats:
            categories_stats[cat] = {"total": 0, "count": 0}
        categories_stats[cat]["total"] += amount
        categories_stats[cat]["count"] += 1

    # Calculate percentages
    total_abs = sum(abs(v["total"]) for v in categories_stats.values()) or 1
    for cat in categories_stats:
        categories_stats[cat]["total"] = round(categories_stats[cat]["total"], 2)
        categories_stats[cat]["percentage"] = round(
            abs(categories_stats[cat]["total"]) / total_abs * 100, 1
        )

    # Prepare transactions for output
    date_col = column_map.get("date", "")
    desc_col = column_map.get("description", "")
    output_transactions = []
    for tx in categorized:
        output_transactions.append({
            "date": tx.get(date_col, ""),
            "description": tx.get(desc_col, ""),
            "amount": tx.get("_amount_parsed", 0),
            "category": tx.get("_category", "Other"),
            "subcategory": tx.get("_subcategory", "")
        })

    # Extract subscriptions
    subscriptions = [
        {"name": tx["description"], "amount": tx["amount"]}
        for tx in output_transactions
        if tx["category"] == "Subscriptions" or tx["category"] == "Abonnements"
    ]

    return {
        "filename": filename,
        "summary": summary,
        "categories": categories_stats,
        "transactions": output_transactions,
        "subscriptions": subscriptions,
        "insights": insights,
        "column_map": column_map
    }
