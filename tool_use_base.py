import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()

# Descrizione del tool: è l'unica cosa che Claude "vede"
tools = [
    {
        "name": "btc_to_sats",
        "description": "Converte un importo in BTC nel numero di satoshi (1 BTC = 100.000.000 sats).",
        "input_schema": {
            "type": "object",
            "properties": {
                "btc": {"type": "number", "description": "Importo in BTC"}
            },
            "required": ["btc"],
        },
    }
]

# domanda singola: funziona
messages = [{"role": "user", "content": "Quanti satoshi sono 0.00421 BTC?"}]
# Check utilizzo tool: messages = [{"role": "user", "content": "Come ti chiami la domenica?"}]
# due utilizzi del tool nello stesso turno - non funziona
# messages = [{"role": "user", "content": "Quanti satoshi sono 0.5 BTC e quanti sono 0.001 BTC?"}]

response = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=1024,
    tools=tools,
    messages=messages,
)

# Riga di debug: quante richieste di tool ha fatto Claude?
print(len([b for b in response.content if b.type == "tool_use"]))

print("stop_reason:", response.stop_reason)
for block in response.content:
    print(block)
    
    # La funzione vera, eseguita dal NOSTRO codice
def btc_to_sats(btc):
    return round(btc * 100_000_000)

# Trova il blocco tool_use
tool_block = next(b for b in response.content if b.type == "tool_use")
result = btc_to_sats(**tool_block.input)

# Aggiungi alla storia: la risposta di Claude + il risultato del tool
messages.append({"role": "assistant", "content": response.content})
messages.append({
    "role": "user",
    "content": [
        {
            "type": "tool_result",
            "tool_use_id": tool_block.id,  # collega il risultato alla richiesta
            "content": str(result),
        }
    ],
})

# Seconda chiamata: Claude formula la risposta finale
final = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=1024,
    tools=tools,
    messages=messages,
)

print("\nRisposta finale:", final.content[0].text)