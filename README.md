# MEENA — Mindful, Empathetic & Expressive Natural Assistant

MEENA is an emotionally intelligent, human-centered neural conversational companion and full-stack AI platform. The project combines a modern Next.js conversational web interface with an end-to-end trained neural conversational engine based on the **Evolved Transformer** architecture (So et al., ICML 2019).

---

## Current Project Status

> **Status:** Active Development (Pre-Training Phase)

- **Neural Architecture (Task 1):** Complete. PyTorch implementation of 1 Evolved Transformer Encoder block and 13 Evolved Transformer Decoder blocks, verified with 12 comprehensive unit tests covering dimensional integrity, causal masking, and autoregressive generation.
- **Dataset & Tokenizer Pipeline (Task 2):** Complete. Custom ByteLevel BPE tokenizer with strict special-token guarantees, multi-turn sliding window conversational parser, and PyTorch `DataLoader` integration, verified with 11 unit tests.
- **Frontend UI & API Layer:** Complete. Next.js 15 App Router interface featuring real-time SSE streaming, Markdown rendering, KaTeX math typesetting, theme customization, and responsive layout.
- **Model Training (Task 3):** Upcoming. Model training pipeline on curated conversational data.

---

## High-Level Neural Architecture

MEENA implements the academic **Evolved Transformer** sequence-to-sequence architecture:

- **1 Evolved Transformer Encoder Block:** Combines wide depthwise separable convolutions ($\text{kernel}=9$) and Gated Linear Units (GLU) in parallel with Multi-Head Self-Attention.
- **13 Evolved Transformer Decoder Blocks:** Features causal depthwise separable convolutions ($\text{kernel}=11$) with strict left-padding, causal self-attention, encoder-decoder cross-attention, Swish-activated feed-forward networks, and residual connections.
- **Autoregressive Generation:** Step-by-step token decoding supporting greedy search, top-$k$ sampling, and top-$p$ (nucleus) sampling with temperature control.
- **Hardware-Aware Design:** Compact baseline configuration ($d_{\text{model}} = 128$, 4 attention heads, 14 total layers, ~5.0M parameters) optimized for consumer GPUs (e.g., NVIDIA RTX 3050 / 4050 with 4–6 GB VRAM) with mixed precision (`torch.amp`) and gradient checkpointing support.

---

## Repository Structure

```text
MEENA-Project/
├── src/                               # Frontend Next.js 15 application
│   ├── app/                           # App Router pages and API routes
│   │   ├── api/chat/route.ts          # Conversational streaming endpoint (SSE)
│   │   ├── api/auth/route.ts          # Session management endpoint
│   │   ├── api/checkout/route.ts      # Subscription & payment verification
│   │   ├── api/ml/route.ts            # Proxy to Python ML microservice
│   │   ├── api/share/route.ts         # Shared conversation links
│   │   ├── layout.tsx                 # Root layout & providers
│   │   └── page.tsx                   # Main conversational interface
│   ├── components/                    # React UI components
│   │   ├── chat/                      # ChatHeader, Composer, MessageBubble, Sidebar
│   │   └── modals/                    # Auth, Settings, Profile, Checkout modals
│   ├── lib/                           # Utility libraries & engine adapters
│   └── stores/                        # Zustand global state (meenaStore)
├── ml-service/                        # Python Machine Learning Service
│   ├── meena_model/                   # Evolved Transformer PyTorch implementation
│   │   ├── config.py                  # Model dataclass configuration & validation
│   │   ├── modules.py                 # GLU, DepthwiseSeparableConv1d, Attention
│   │   ├── encoder.py                 # 1-block Evolved Transformer Encoder
│   │   ├── decoder.py                 # 13-block Evolved Transformer Decoder
│   │   └── model.py                   # Full Seq2Seq model & autoregressive generation
│   ├── data_pipeline/                 # Conversational data ingestion & tokenization
│   │   ├── config.py                  # Data pipeline configuration
│   │   ├── dataset.py                 # PyTorch Dataset & dynamic padding collator
│   │   ├── dataset_prep.py            # Multi-turn turn extraction & cleaning
│   │   └── tokenizer.py               # ByteLevel BPE tokenizer wrapper
│   ├── data/                          # Dataset artifacts & trained tokenizer
│   │   ├── processed/                 # Train/val/test splits & metadata
│   │   └── tokenizer/                 # Trained tokenizer model & config
│   ├── tests/                         # Automated unit test suites
│   │   ├── test_evolved_transformer.py # 12 model architecture tests
│   │   └── test_data_pipeline.py      # 11 data & tokenizer pipeline tests
│   ├── main.py                        # FastAPI microservice for auxiliary ML tasks
│   ├── run_data_pipeline.py           # Pipeline runner script
│   └── requirements.txt               # Python package dependencies
├── .env.example                       # Environment variables template
├── .gitignore                         # Comprehensive Git ignore rules
├── brandGuidelines.md                 # Design tokens, typography & color system
├── Gemini.md                          # Master architectural directive & engineering specification
├── package.json                       # Node.js project manifest & scripts
├── pnpm-lock.yaml                     # Pinned frontend dependency lockfile
└── tsconfig.json                      # Strict TypeScript compiler configuration
```

---

## Prerequisites

- **Node.js:** v18.18.0 or higher (v20+ recommended)
- **Package Manager:** `pnpm` (v9+)
- **Python:** v3.10 or higher (v3.11/v3.12 recommended; PyTorch compatible)
- **GPU (Optional):** NVIDIA GPU with CUDA support for accelerated model training

---

## Getting Started

### 1. Environment Configuration

Copy the example environment file and fill in your local credentials:

```bash
cp .env.example .env.local
```

### 2. Frontend Setup (Next.js)

Install dependencies and start the development server:

```bash
pnpm install
pnpm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

### 3. Python ML Service Setup

Set up a virtual environment and install the required dependencies:

```bash
# Create and activate virtual environment
python -m venv venv

# On Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r ml-service/requirements.txt
```

> **Note on PyTorch with CUDA:** For GPU acceleration, install the CUDA-enabled build of PyTorch following the official instructions at [pytorch.org](https://pytorch.org/get-started/locally/).

---

## Running Verification Tests

Run the full automated test suite (23 unit tests) covering the Evolved Transformer model architecture and data pipeline:

```bash
python -m unittest discover -s ml-service/tests -p "test_*.py" -v
```

To run individual test suites:

```bash
# Architecture verification (12 tests)
python -m unittest ml-service/tests/test_evolved_transformer.py -v

# Data pipeline & tokenizer verification (11 tests)
python -m unittest ml-service/tests/test_data_pipeline.py -v
```

---

## Running the Data Pipeline

To re-run the conversational data pipeline, train the tokenizer, and verify PyTorch `DataLoader` batching:

```bash
python ml-service/run_data_pipeline.py
```

---

## Large Files & Artifacts Notice

- **Datasets:** The preprocessed conversational splits in `ml-service/data/processed/` (`train.jsonl`, `val.jsonl`, `test.jsonl` totaling ~10.2 MB) can be deterministically regenerated at any time using `run_data_pipeline.py`.
- **Model Checkpoints:** Future trained model weights (`*.pt`, `checkpoints/`) should be tracked using **Git LFS** or stored externally (e.g., Hugging Face Hub, AWS S3, or Supabase Storage) to prevent repository bloat.

---

## License & Attribution

This project is developed under the specifications defined in `Gemini.md`. The Evolved Transformer architecture is based on the research by So, Liang, & Le (Google Brain, ICML 2019).
