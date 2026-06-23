from langchain.tools import tool
from sentence_transformers import SentenceTransformer
from rag.vector_store import get_collection

_embedder = SentenceTransformer("all-MiniLM-L6-v2")

@tool
def retrieve_financial_context(query: str, ticker: str, top_k: int = 4) -> dict:
    """
    Retrieves qualitative financial context (like management commentary, risk factors, or strategic guidance) 
    from ingested documents (like 10-K filings) for a specific ticker.
    """
    collection = get_collection()
    
    # Check if collection is empty or doesn't have documents
    if collection.count() == 0:
        return {
            "chunks": [],
            "sources": [],
            "ticker": ticker.upper(),
            "message": "No documents ingested in the system."
        }

    # Embed the query
    query_embedding = _embedder.encode([query]).tolist()[0]

    # Query ChromaDB, filtering by the requested ticker
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where={"ticker": ticker.upper()}
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]

    if not documents:
        return {
            "chunks": [],
            "sources": [],
            "ticker": ticker.upper(),
            "message": "No documents ingested for this specific ticker."
        }

    # Extract unique sources and document types
    sources = list(set([m.get("source") for m in metadatas if m.get("source")]))
    doc_types = list(set([m.get("doc_type") for m in metadatas if m.get("doc_type")]))

    return {
        "chunks": documents,
        "sources": sources,
        "doc_type": doc_types,
        "ticker": ticker.upper()
    }
