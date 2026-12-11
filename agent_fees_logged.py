import requests
import anthropic
from dotenv import load_dotenv
import json
import logging
import time

logging.basicConfig(
    filename="agent_audit.log",
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    encoding="utf-8",
)
# non ci interessa il logging a livello INFO della libreria httpx
logging.getLogger("httpx").setLevel(logging.WARNING)

load_dotenv()
client = anthropic.Anthropic()

FEES_URL = "https://mempool.space/api/v1/fees/recommended"

# --- La funzione vera: chiama un'API pubblica con messaggi di errore che distinguono la causa ---
def get_bitcoin_fees():
    try:
        r = requests.get(FEES_URL, timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.Timeout:
        raise RuntimeError("ERRORE TEMPORANEO: timeout. Puoi riprovare una volta.")
    except requests.ConnectionError:
        raise RuntimeError("ERRORE TEMPORANEO: rete non raggiungibile. Puoi riprovare una volta.")
    except requests.HTTPError as e:
        raise RuntimeError(
            f"ERRORE PERMANENTE: il servizio ha risposto {e.response.status_code}. "
            "Non riprovare: è un problema di configurazione, non di rete."
        )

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
        system=(
    "Sei un assistente che usa tool per ottenere dati in tempo reale. "
    "Se un tool fallisce, dillo chiaramente indicando la causa riportata dal tool. "
    "Non usare mai dati di memoria al posto di dati in tempo reale, non stimare valori "
    "mancanti e non suggerire siti esterni."
),
    )
    print(f"--- Giro {i + 1}: stop_reason = {response.stop_reason}")

    if response.stop_reason != "tool_use":
        print(response.content[0].text)   # print a terminale
        logging.info(f"risposta finale (giro {i + 1}): {response.content[0].text[:300]}") # print a log
        break

    messages.append({"role": "assistant", "content": response.content})
    tool_results = []
    for block in response.content:
        if block.type == "tool_use":
            inizio = time.time()
            try:
                result = TOOL_FUNCTIONS[block.name](**block.input)
                is_error = False
            except Exception as e:
                result = f"Errore: {e}"
                is_error = True
            durata = time.time() - inizio

            logging.info(
                f"tool={block.name} | input={json.dumps(block.input)} | "
                f"errore={is_error} | durata={durata:.2f}s | risultato={str(result)[:200]}"
            )
            print(f"   {block.name}({block.input}) -> {result}")
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": str(result),
                "is_error": is_error,
            })
    messages.append({"role": "user", "content": tool_results})

else:
    msg = "Raggiunto il limite di iterazioni senza una risposta finale"
    print("ATTENZIONE:", msg)
    logging.warning(msg)