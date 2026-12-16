# AnimaOCR frontend

React + Vite chat interface for the AnimaOCR backend. A user attaches an image
(optionally with a caption), sends it to the backend for OCR, and sees the
recognized text in the conversation.

## Run

Start the backend first (see [Backend/README.md](../../Backend/README.md)), then:

```powershell
cd "Frontend/OCR Frontend"
npm install
npm run dev
```

The app calls `http://localhost:8000` by default. To point at another backend,
copy `.env.example` to `.env` and set `VITE_API_URL`. When using a different
frontend origin, add it to the backend's `ALLOWED_ORIGINS`.

## What it does

- The paperclip button opens a file picker for JPEG, PNG, WebP, BMP, TIFF or GIF
  images (up to 10 MB). The image is converted to base64 in the browser.
- The model dropdown lists `CRNN VGG16-BN` (`crnn_vgg16_bn`) and
  `CRNN + Qwen3-8B` (`llm`). The second option runs CRNN recognition and then
  Qwen OCR post-processing through the backend.
- Sending a message POSTs `{"image": "<base64>", "model": "<model id>"}` to
  `{VITE_API_URL}/api/ocr`.
- The user message shows the image preview (while the page is open); the bot
  reply shows the recognized text, the model that produced it, and, when
  available, the OCR confidence.
- The textarea is an optional client-side caption. It is shown in the chat but is
  not sent to the OCR endpoint.
- Each chat in the sidebar can be renamed inline and deleted. Renaming commits on
  Enter or blur, and Escape cancels. Deletion opens a centered confirmation modal
  with Back and Delete actions, removes the chat from cookies, and selects the
  next chat if the active one was deleted.

Chats are saved in browser cookies with `universal-cookie`:

- `anima_chats_0`, `anima_chats_1`, ... hold the base64url-encoded chat JSON,
  split into chunks below the browser's per-cookie size limit.
- `anima_chats_chunks` stores the number of chunks.
- History expires after 30 days. Chats are ordered newest first and trimmed from
  the oldest end when the cookie budget is full.
- Image previews are not stored in cookies because images would exceed cookie
  limits. Only message text, timestamps, model name, confidence and the uploaded
  filename are persisted.

The backend has no chat storage endpoints; cookies are entirely client-side.

## Scripts

```powershell
npm run dev      # development server
npm run build    # production build
npm run lint     # ESLint
npm run preview  # preview the production build
```
