from langchain_community.document_loaders import TextLoader, DirectoryLoader
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.tools.retriever import create_retriever_tool

# 1. Initialize Embeddings (Turns text into numbers)
embeddings = OpenAIEmbeddings()

# 2. Build the Vector Store (Run this once or on app startup)
def build_vector_store():
    # Load all text files from a 'docs' folder
    loader = DirectoryLoader("./docs", glob="**/*.txt", loader_cls=TextLoader)
    docs = loader.load()
    
    # Split text into chunks (AI can't read whole books at once)
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    splits = text_splitter.split_documents(docs)
    
    # Save to local folder 'chroma_db'
    vectorstore = Chroma.from_documents(documents=splits, embedding=embeddings, persist_directory="./chroma_db")
    return vectorstore

# 3. Create the Retriever Tool
def get_hotel_policy_tool():
    # Load existing DB
    vectorstore = Chroma(persist_directory="./chroma_db", embedding_function=embeddings)
    retriever = vectorstore.as_retriever()
    
    # Wrap it as a Tool for the Agent
    tool = create_retriever_tool(
        retriever,
        "search_hotel_policy",
        "Searches and returns documents regarding hotel policies, amenities, check-in times, and general FAQs."
    )
    return tool