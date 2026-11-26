
from dotenv import load_dotenv
load_dotenv()


from langchain_community.document_loaders import PyPDFLoader, PyPDFDirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_groq import ChatGroq
from langchain_ollama import OllamaEmbeddings
from langchain_community.vectorstores import InMemoryVectorStore
from langchain.tools import tool
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
import streamlit as st

# data in st session
if "document_uploaded" not in st.session_state:
    st.session_state.document_uploaded = None

if "agent" not in st.session_state:
    st.session_state.agent = None

if "vector_store" not in st.session_state:
    st.session_state.vector_store = None

if "messages" not in st.session_state:
    st.session_state.messages = []

#load the docs
def process_document(path):
    loader = PyPDFDirectoryLoader(path)
    docs= loader.load()
    #split into chunks
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    splitted_docs = splitter.split_documents(documents=docs)

    #embeddings and vector
    embeddings = OllamaEmbeddings(
        model="nomic-embed-text"
    )
    vector_store = InMemoryVectorStore.from_documents(
        documents=splitted_docs,
        embedding=embeddings
    )

    #create a agent - tool, llm, prompt

    @tool
    def retriever_tool(query: str):
        """
        You are a helpful assistant that answers questions using retrieved context. 
        My knowledge base consists of the details from the uploaded document. 
        ALWAYS use the `retrieve_context` tool for questions requiring external knowledge.
        """
        print("Query: ", query)
        docs = vector_store.similarity_search(query=query, k=4)# 4 most similar chunks wwe will get
        content = ""

        for doc in docs:
            content = doc.page_content+"\n\n"
        print("Content", content)
        return content
    
    llm = ChatGroq(
        model="openai/gpt-oss-20b",
        temperature=0.7
    )

    System_Prompt = """ 
        You are a helpful assistant that answers questions using retrieved context.
        ALWAYS use the 'retriever_tool' tool for questions requiring external knowledge.
    """
    memory = InMemorySaver()
    agent = create_agent(
        model=llm,
        tools=[retriever_tool],
        system_prompt=System_Prompt,
        checkpointer=memory
    )

    st.session_state.agent = agent
    st.session_state.document_uploaded = True




### upload ui
if not st.session_state.document_uploaded:
    uploaded = st.file_uploader(label="Select PDF File", type=["pdf"], accept_multiple_files=True)
    if uploaded:
        with st.spinner("Processing..."):
            path="./doc_files/"
            for file in uploaded:
                with open(path+file.name, "wb") as f:
                    f.write(file.getvalue())

            process_document(path)
            st.rerun()


### chat ai
if st.session_state.document_uploaded and st.session_state.agent:
    for message in st.session_state.messages:
        role = message.get("role")
        content = message.get("content")
        st.chat_message(role).markdown(content)

    query = st.chat_input("Ask anything related to uploaded docs...")
    if query:
        st.session_state.messages.append({"role":"user", "content":query})
        st.chat_message("user").markdown(query)
        response = st.session_state.agent.invoke(
            {"messages": [{"role":"user", "content": query}]},
            {"configurable": {"thread_id": 1}}
        )
        answer = response["messages"][-1].content
        st.chat_message("ai").markdown(answer)
        st.session_state.messages.append({"role":"ai", "content":answer})









# while True:
#     query = input("User: ")
#     if query.lower() == "quit":
#         break
#     response = agent.invoke(
#         {"messages": [{"role":"user", "content": query}]},
#         {"configurable":{"thread_id": 1}}
#         )
#     result = response["messages"][-1].content

#     print("AI: ", result)