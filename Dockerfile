# ArsGuard MCP server over stdio (for MCP directories such as Glama and for local use).
# The model (1.1 GB) is downloaded from Hugging Face on the first tool call; mount a volume at /root/.cache/huggingface to keep it.
FROM python:3.12-slim
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch  && pip install --no-cache-dir arsguard==1.1.0
ENTRYPOINT ["arsguard", "mcp"]
