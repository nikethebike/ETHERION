
# ETHERION Semantic Quality Engine v0.1

## 1. Purpose

Evaluate the semantic and technical quality of curated
training documents before they can be considered for
language model training.

The engine must not modify source documents.

## 2. Evaluation dimensions

### 2.1 Content integrity
- Empty or nearly empty content.
- Broken text extraction.
- HTML and navigation artifacts.
- Invalid Unicode sequences.
- Excessive whitespace.

### 2.2 Semantic completeness
- Suspiciously short sections.
- Incomplete sentences.
- Abrupt document endings.
- Headings without meaningful content.
- Excessive repetitive content.

### 2.3 Technical content
- Code block integrity.
- Suspiciously truncated code examples.
- Empty code blocks.
- Excessively large code blocks.
- Code-to-text ratio.

### 2.4 Language and classification
- Language consistency.
- Category consistency.
- Unexpected language mixing.
- Metadata and document type consistency.

### 2.5 Duplication
- Repeated paragraphs.
- Repeated headings.
- Repeated code blocks.
- Near-duplicate documents.

## 3. Classification

Each document receives one status:

- excellent
- good
- review_required
- poor
- invalid

Classification must include:
- quality score (0-100)
- detected issues
- evaluation reasons
- document ID

## 4. Important constraints

- Never modify original corpus records.
- Never grant training approval automatically.
- Never silently delete documents.
- Preserve source provenance.
- Distinguish warnings from validation errors.
- Every classification must be reproducible.
- Use deterministic rules in v0.1.
- Do not claim semantic correctness based only on structural checks.

## 5. Output

Generate:

- semantic-quality-report.json
- semantic-quality-summary.json

The report must contain per-document results,
aggregate statistics, issue counts and engine version.

## 6. Training approval

Semantic evaluation is not legal approval.

All documents must retain:

training_approved = false

until their source permissions have been independently reviewed.
