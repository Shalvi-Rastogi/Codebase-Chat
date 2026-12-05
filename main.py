import logging
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from cloner import clone_repo, cleanup_repo
from parser import parse_repo
from embedder import index_chunks
from main_test import search
from llm import (
    ImageGenerationError,
    ask_llm,
    generate_image,
    is_image_request,
)

app = FastAPI()
logger = logging.getLogger(__name__)

class LoadRequest(BaseModel):
    github_url: str

class ChatRequest(BaseModel):
    question: str

@app.post("/load")
def load_repo(req: LoadRequest):
    path = clone_repo(req.github_url)
    try:
        chunks = parse_repo(path)
        if not chunks:
            raise HTTPException(
                status_code=422,
                detail=(
                    "No indexable functions or methods were found in supported "
                    "source files. The repository may contain only documentation, "
                    "data, binaries, or unsupported/unparseable code."
                ),
            )
        count = index_chunks(chunks)
        return {"status": "indexed", "chunks": count}
    finally:
        cleanup_repo(path)

@app.post("/chat")
def chat(req: ChatRequest):
    logger.info("Chat request received; searching indexed code.")
    chunks = search(req.question, top_k=5)
    logger.info("Code search completed; retrieved %d chunks.", len(chunks))
    answer = ask_llm(req.question, chunks)
    logger.info("Text answer generated.")
    response = {"answer": answer, "sources": chunks}
    if is_image_request(req.question):
        logger.info("Image request detected; starting image generation.")
        try:
            response["image"] = generate_image(req.question, chunks)
        except ImageGenerationError as error:
            logger.exception("Image generation failed.")
            response["image_error"] = str(error)
        else:
            logger.info("Image generation completed.")
    return response
