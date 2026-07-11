import os
import uvicorn

if __name__ == "__main__":
    # Hugging Face sets the PORT environment variable (defaulting to 7860)
    port = int(os.environ.get("PORT", 7860))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port)
