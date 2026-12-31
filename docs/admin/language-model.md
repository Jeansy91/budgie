# Local language model

Budgie sorts with a small AI that is built in and learns from your corrections. If it is unsure, a language model can take a second look. It runs in [Ollama](https://ollama.com) on your own server, no graphics card needed.

You can do without it. After a few weeks of corrections, the built-in AI knows most of your payees.

## What it needs

- About **6 to 8 GB of memory** for a model with 7 to 8 billion parameters.
- **Time:** some seconds per transaction on a CPU. It works in the background after an import.
- Some gigabytes of disk space for the model.

## Turn it on

1. Start Ollama:

   ```sh
   docker compose --profile ai up -d
   ```

2. Download a model:

   ```sh
   docker compose exec ollama ollama pull qwen2.5:7b
   ```

3. Set the address in `.env`:

   ```sh
   BUDGIE_OLLAMA_URL=http://ollama:11434
   ```

4. Restart the API:

   ```sh
   docker compose up -d api
   ```

**Categories › Automation** now shows the language model as **Ready**.

For later updates, add `COMPOSE_PROFILES=ai` to `.env`. Then `docker compose up -d` includes Ollama on its own.

## Another model

Download it as in step 2 and enter its name as `BUDGIE_OLLAMA_MODEL`. Smaller models are faster and make more mistakes.

An Ollama that already runs elsewhere works too, if the `api` container can reach it. Transaction texts then travel to that machine.

## What it gets to see

For each unclear transaction: payee, text and amount, the list of your categories and a few similar transactions you have already sorted. All of it stays between the two containers. Ollama only has internet access to download models.

## Turn it off

Empty `BUDGIE_OLLAMA_URL`, then:

```sh
docker compose up -d api
docker compose --profile ai stop ollama
```
