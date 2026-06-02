from tavily import TavilyClient
import re
client = TavilyClient(api_key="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")

# Use exact_match=True to only return results containing the exact phrase(s) inside quotes
response = client.search(
   query="mini projecteur portable LED LEX prix FCFA Côte d'Ivoire",
   search_depth="advanced",
   max_results=5
)

print("results:", len(response.get("results", [])))
# for r in response.get("results", []):
#     print("-", r.get("url"), "|", r.get("title"))

price_pattern = re.compile(r"(\d[\d\s\.,]{2,})\s*(FCFA|F\s*CFA|XOF)", re.IGNORECASE)

for r in response.get("results", []):
    url = r.get("url")
    title = r.get("title")
    content = (r.get("content") or "")
    prices = [m[0].strip() + " " + m[1].upper() for m in price_pattern.findall(content)]
    print(f"- {url} | {title}")
    print("  prix détectés:", prices[:5] if prices else "aucun")