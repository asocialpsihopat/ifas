# Future Enhancements (Post‑MVP)

## Short‑term
- [ ] **5‑scale sentiment**: Upgrade sentiment field to store more granular values (e.g., integer 1‑5 or float -1..1). Update chunking prompts and database accordingly.
- [ ] **Auto‑extraction of filters from user questions**: Use LLM to detect mentions of year, age group, job field, etc., and apply as metadata filters before vector search (if cost‑effective).
- [ ] **React admin panel**: Replace Jinja2 templates with a modern React frontend for better UX.
- [ ] **More messengers**: Add bots for VK, WhatsApp, etc. (using appropriate libraries).
- [ ] **Static analysis (enhanced)**:
  - Enable MyPy strict mode (`disallow_untyped_defs = true`) - ~25 fixes needed
  - Add more Ruff rules for stricter linting
  - Integrate mutation testing with `mutmut`
  - Current status: basic configuration working

## Medium‑term
- [ ] **Link chunks to festival services**:
  - Create descriptions of all festival services (about 100, each with a few paragraphs).
  - Index service descriptions as another vector collection.
  - For each chunk, compute similarity to service descriptions and propose automatic tagging.
  - Allow manual correction in admin panel.
  - Answer questions like "what are the main problems for the water service?".
- [ ] **Blind spot detection**:
  - Analyze chunks of type "problem" or "idea" that have low similarity to any service description.
  - Flag them as potential blind spots (needs new service or attention).
- [ ] **Volunteer feedback**:
  - Import volunteer feedback (different CSV schema).
  - Store with a `source_type` field ('guest' or 'volunteer') and additional metadata (service name, role).
  - Allow cross‑analysis (e.g., "what do volunteers complain about that guests also mention?").
- [ ] **Integrate mutation testing** into CI pipeline using `mutmut` to automatically improve test quality and catch weak tests.

## Long‑term
- [ ] **Feedback trends over years**: More sophisticated comparison (e.g., "how did the sentiment about food change from 2023 to 2025?").
- [ ] **Anomaly detection**: Find unusually negative or positive chunks for a given topic.
- [ ] **Automated report generation**: Weekly/monthly summaries for organizers.
- [ ] **Integration with other internal tools** (e.g., task trackers).

## Architectural Notes for Future
- The `chunks.metadata` JSONB field can accommodate new attributes without schema changes.
- The abstract LLM provider allows switching models or adding new ones.
- The vector index in pgvector supports multiple collections (e.g., service descriptions) via separate tables or partitioning.
- Use Alembic for all schema migrations.
