import os
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from rag.vector_store import get_collection

# Initialize the lightweight embedding model
# all-MiniLM-L6-v2 produces high-quality embeddings very quickly
_embedder = SentenceTransformer("all-MiniLM-L6-v2")

def ingest_document(file_path: str, ticker: str, doc_type: str = "10-K") -> int:
    """
    Loads a PDF, splits it into chunks, embeds them, and stores them in ChromaDB.
    Returns the number of chunks successfully stored.
    """
    if not os.path.exists(file_path):
        raise ValueError(f"File not found: {file_path}")

    # 1. Load the PDF
    loader = PyPDFLoader(file_path)
    documents = loader.load()

    # 2. Split the text into overlapping chunks for better retrieval context
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=512,
        chunk_overlap=64
    )
    chunks = text_splitter.split_documents(documents)

    if not chunks:
        return 0

    # Extract raw text for embedding
    texts = [chunk.page_content for chunk in chunks]

    # 3. Create Embeddings
    embeddings = _embedder.encode(texts).tolist()

    # 4. Prepare metadata and IDs
    metadatas = []
    ids = []
    for i in range(len(chunks)):
        metadatas.append({
            "ticker": ticker.upper(),
            "doc_type": doc_type,
            "source": file_path,
            "chunk_index": i
        })
        ids.append(f"{ticker.upper()}_{doc_type}_{i}")

    # 5. Store in ChromaDB
    collection = get_collection()
    collection.upsert(
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids
    )

    return len(chunks)
