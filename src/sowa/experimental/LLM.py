from haystack.nodes import PromptNode, EmbeddingRetriever
from haystack.document_stores import FAISSDocumentStore
from haystack.components.embedders import SentenceTransformersTextEmbedder, SentenceTransformersDocumentEmbedder
text_to_embed = "I love pizza!"

text_embedder = SentenceTransformersTextEmbedder()
text_embedder.warm_up()

print(text_embedder.run(text_to_embed))

# {'embedding': [-0.07804739475250244, 0.1498992145061493,, ...]}
from haystack.pipelines import Pipeline, PromptTemplate

# 1. Индекс
store = FAISSDocumentStore(embedding_dim=768, faiss_index_factory_str="Flat")
embedder = SentenceTransformersTextEmbedder(model_name="intfloat/multilingual-e5-base")
docs = [ {"content": txt, "meta": {"source": path}} for txt,path in loader() ]
store.write_documents(docs)
store.update_embeddings(embedder)

# 2. Retrieval + LLM
retriever = EmbeddingRetriever(document_store=store, embedding_model=embedder)
template = PromptTemplate("""
Ты — помощник. Если ответа нет в CONTEXT, скажи 'нет сведений'.
Вопрос: {query}
CONTEXT:
{join(documents)}
""", output_parser="str")
llm = PromptNode(model_name="TheBloke/Llama-2-7b-chat-GGUF", default_prompt_template=template)

pipe = Pipeline()
pipe.add_node(component=retriever, name="R", inputs=["Query"])
pipe.add_node(component=llm, name="L", inputs=["R"])

# 3. Вызов
resp = pipe.run(query="Как оформить командировку?")
print(resp["L"]["answers"][0].answer)