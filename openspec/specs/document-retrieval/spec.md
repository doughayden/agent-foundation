# document-retrieval Specification

## Purpose

Lets the agent answer questions from a small document corpus shipped with the package, by searching it with a tool whose calls and results appear in the session like any other function call.

## Requirements

### Requirement: Agent searches the shipped corpus through a function tool
The agent SHALL expose a search tool that takes a natural-language query and returns the corpus passages most relevant to it. The search SHALL run as a client-side function call, so the call and its results are recorded as function call and function response events in the session.

#### Scenario: Question answered from the corpus
- **WHEN** a user asks a question whose answer is in the corpus
- **THEN** the session records a call to the search tool with a query, and a function response containing the passage that holds the answer

#### Scenario: Search works with any function-calling model
- **WHEN** the agent's model is swapped for any model that supports function calling
- **THEN** the search tool is offered and called the same way, with no model-specific search feature involved

### Requirement: Successful searches return ranked passages
A successful search SHALL return a success status and a ranked list of at most a fixed number of results. Each result SHALL carry a title naming its document and section, a URL identifying the source section, and the section's text.

#### Scenario: Results carry title, URL and content
- **WHEN** the search tool runs a query that matches corpus sections
- **THEN** it returns `{"status": "success", "results": [...]}` where every result has non-empty `title`, `url` and `content` fields, most relevant first

#### Scenario: Result count is capped
- **WHEN** a query is relevant to more sections than the result cap
- **THEN** the response holds exactly the cap's number of results

### Requirement: Search failures return an error status instead of raising
When a search cannot complete, the tool SHALL return an error status with a machine-readable code and a human-readable message, rather than raising, so the model sees the failure and can retry or answer without it.

#### Scenario: Empty query
- **WHEN** the search tool is called with an empty or whitespace-only query
- **THEN** it returns `{"status": "error", ...}` with a code naming the empty query, and makes no embedding call

#### Scenario: Embedding service failure
- **WHEN** embedding the query fails, for example because credentials are missing or the service errors
- **THEN** the tool returns `{"status": "error", ...}` with a code naming the search failure, logs the exception, and the agent turn continues

#### Scenario: Missing or unreadable index
- **WHEN** the shipped index file is missing or cannot be parsed
- **THEN** the tool returns `{"status": "error", ...}` with a code naming the index failure, and logs the exception

### Requirement: Importing the agent needs no network or credentials
Loading the agent module SHALL NOT read the index, create an embedding client or make any network call. The index SHALL be loaded from the package on the first search and reused for later searches in the same process.

#### Scenario: Import without credentials
- **WHEN** the agent module is imported in an environment with no Google credentials and no network
- **THEN** the import succeeds

#### Scenario: Index loaded once
- **WHEN** the search tool runs twice in one process
- **THEN** the index file is read only on the first run

### Requirement: Searches embed the query with the model that built the index
Each search SHALL embed the query with the same embedding model and vector size recorded in the index, and SHALL read the corpus vectors from the shipped index rather than embedding the corpus at runtime.

#### Scenario: One embedding call per search
- **WHEN** the search tool runs one query against a loaded index
- **THEN** it makes exactly one embedding call, for the query, with the model and vector size the index records
