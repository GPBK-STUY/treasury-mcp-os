# TreasuryOS hosted MCP server (for Claude, ChatGPT and Gemini custom connectors)
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "mcp[cli]>=1.26,<2" "pandas>=2.1.0" "pydantic>=2.0.0" "pydantic-settings>=2.0.0"
COPY server.py models.py ./
COPY tools ./tools
COPY sample_data ./sample_data
ENV MCP_TRANSPORT=streamable-http \
    HOST=0.0.0.0 \
    PORT=8080 \
    TREASURYOS_HOSTED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "server.py"]
