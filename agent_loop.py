import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()

# --- Le funzioni vere (il nostro codice) ---
def btc_to_sats(btc):
    return round(btc * 100_000_000)

def sats_to_btc(sats):
    return sats / 100_000_000

# Dizionario: nome del tool -> funzione da eseguire
TOOL_FUNCTIONS = {
    "btc_to_sats": btc_to_sats,
    "sats_to_btc": sats_to_btc,
}

# --- Le descrizioni (quello che vede Claude) ---
tools = [
    {
        "name": "btc_to_sats",
        "description": "Converte un importo in BTC nel numero di satoshi.",
        "input_schema": {
            "type": "object",
            "properties": {"btc": {"type": "number", "description": "Importo in BTC"}},
            "required": ["btc"],
        },
    },
    {
        "name": "sats_to_btc",
        "description": "Converte un numero di satoshi in BTC.",
        "input_schema": {
            "type": "object",
            "properties": {"sats": {"type": "number", "description": "Numero di satoshi"}},
            "required": ["sats"],
        },
    },
]

messages = [{
    "role": "user",
    "content": "Quanti sats sono 0.5 BTC e 0.001 BTC? E quanti BTC sono 250000 sats?",
}]

MAX_ITERAZIONI = 5  # sicurezza: evita loop infiniti

for i in range(MAX_ITERAZIONI):
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        tools=tools,
        messages=messages,
    )
    print(f"--- Giro {i + 1}: stop_reason = {response.stop_reason}")

    # Claude ha finito: stampa la risposta ed esci dal ciclo
    if response.stop_reason != "tool_use":
        print(response.content[0].text)
        break

    # Altrimenti: esegui TUTTI i tool richiesti, uno risultato per ciascuno
    messages.append({"role": "assistant", "content": response.content})
    tool_results = []
    for block in response.content:
        if block.type == "tool_use":
            result = TOOL_FUNCTIONS[block.name](**block.input)
            print(f"   {block.name}({block.input}) -> {result}")
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": str(result),
            })
    messages.append({"role": "user", "content": tool_results})