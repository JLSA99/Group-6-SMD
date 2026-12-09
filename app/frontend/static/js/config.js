// Where the API is: the only line to change when the API moves.
// "" means the same address as the pages (FastAPI serves both, as with uv run fastapi dev).
// In the web container (nginx), this file is written again at start from the API_BASE
// environment variable, for example API_BASE=https://<api>.azurecontainerapps.io
window.API_BASE = "";
