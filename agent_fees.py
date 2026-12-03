import requests
import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()

FEES_URL = "https://mempool.space/api/v1/fees/recommended-sbagliato"

# --- La funzione vera: chiama un'API pubblica ---
def get_bitcoin_fees():
    r = requests.get(FEES_URL, timeout=10)   # timeout: mai chiamare una rete senza
    r.raise_for_status()                      # trasforma 404/500 in eccezione
    return r.json()

TOOL_FUNCTIONS = {"get_bitcoin_fees": get_bitcoin_fees}

# --- La descrizione per Claude ---
tools = [
    {
        "name": "get_bitcoin_fees",
        "description": (
            "Restituisce le fee consigliate per una transazione Bitcoin in questo momento, "
            "in sat/vB, per diverse priorità di conferma (fastestFee, halfHourFee, "
            "hourFee, economyFee, minimumFee)."
        ),
        "input_schema": {"type": "object", "properties": {}},  # nessun parametro
    }
]

messages = [{
    "role": "user",
    "content": "Quanto costerebbe oggi una transazione Bitcoin se la voglio confermata entro circa un'ora? Considera una transazione di 140 vbyte.",
}]

MAX_ITERAZIONI = 5

for i in range(MAX_ITERAZIONI):
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        tools=tools,
        messages=messages,
    )
    print(f"--- Giro {i + 1}: stop_reason = {response.stop_reason}")

    if response.stop_reason != "tool_use":
        print(response.content[0].text)
        break

    messages.append({"role": "assistant", "content": response.content})
    tool_results = []
    for block in response.content:
        if block.type == "tool_use":
            try:
                result = TOOL_FUNCTIONS[block.name](**block.input)
                is_error = False
            except Exception as e:
                result = f"Errore: {e}"
                is_error = True
            print(f"   {block.name}({block.input}) -> {result}")
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": str(result),
                "is_error": is_error,
            })
    messages.append({"role": "user", "content": tool_results})