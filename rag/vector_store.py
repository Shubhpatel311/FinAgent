import os
import chromadb
from chromadb.config import Settings

# We store our vector database locally in this folder
CHROMA_DB_PATH = "./chroma_db"

# Create the persistent client as a singleton to avoid multiple connections
_client = chromadb.PersistentClient(path=CHROMA_DB_PATH, settings=Settings(anonymized_telemetry=False))

def get_collection(name: str = "financial_docs"):
    """
    Returns the specified ChromaDB collection, creating it if it doesn't exist.
    """
    return _client.get_or_create_collection(name=name)
