# Concept: AST-Based Code Chunking Strategy
### *Turning "Lines of Text" into "Units of Logic"*

## 1. Core Philosophy
Standard chunking treats code as a flat string of characters. **AST (Abstract Syntax Tree) Chunking** treats code as a hierarchical structure of logical nodes.

The goal is to respect the **Semantic Boundaries** of the programming language. In Python, the atomic unit of retrieval should not be an arbitrary "500-character block," but rather a **Class**, a **Function**, or a **Method**.

## 2. The Architecture

### Phase A: Parsing (The "Map")
Instead of reading the file line-by-line, we parse the entire file content into an AST.
* **Input:** Raw Python Source Code (`.py` file).
* **Process:** Use Python's built-in `ast` module or `tree-sitter`.
* **Output:** A Tree Structure where nodes represent logical constructs (`FunctionDef`, `ClassDef`, `ImportFrom`, etc.).

### Phase B: Traversal & Extraction (The "Cut")
We traverse the tree to identify "Top-Level Nodes" that serve as independent logical units.

**The Hierarchy of Priority:**
1.  **Level 1 (Top Priority):** `ClassDef` and `FunctionDef`.
2.  **Level 2 (Context):** `Module` level docstrings or global variables.
3.  **Level 3 (Detail):** Statements inside functions (only used if splitting is needed).

---

## 3. The Chunking Logic (Pseudo-Algorithm)

Here is the logical flow of how the chunker should make decisions:

#### Step 1: Identify "Atomic Blocks"
Iterate through the top-level nodes of the file.
* If the node is an **Import** statement → Group them together into a "Context Chunk" (optional, usually skipped for RAG).
* If the node is a **Global Variable/Constant** → Add to a global context buffer.
* If the node is a **Function** or **Class** → Mark as a **Candidate Chunk**.

#### Step 2: Evaluate Size & Integrity
For each Candidate Chunk (e.g., a function `def calculate_metric()`):
* **Case A: Perfect Size.**
    * *Condition:* `len(node_text) < chunk_size`
    * *Action:* Keep the node intact. The chunk contains the *entire* function (decorators, signature, body, return).
* **Case B: Too Large.**
    * *Condition:* `len(node_text) > chunk_size`
    * *Action:* Perform **Recursive Splitting**.
        * Keep the **Signature** (def line) and **Docstring** as a persistent header.
        * Split the *body* of the function into smaller blocks (e.g., loop blocks or if/else blocks) while attaching the header to every chunk.

#### Step 3: Context Injection (The "Secret Sauce")
Code relies on scope. A method inside a class loses meaning if extracted without the class context.
* **Rule:** If a node is a `Method` inside a `Class`, the chunk text must be enriched.
* **Action:** Prepend the Class Name or Parent Context to the chunk text.
    * *Raw:* `def get_name(self): ...`
    * *Enriched Chunk:* `Class: UserData > Method: get_name(self) ...`

---

## 4. Comparison: Naive vs. AST

Let's look at how they handle a file with a large Class and several methods.

### ❌ Naive Approach (Line-Based)
> *Blindly cuts at character 500 and 1000.*

* **Chunk 1:** Contains imports, the class definition, and the **first half** of `method_A`.
* **Chunk 2:** Contains the **second half** of `method_A` (broken syntax) and the start of `method_B`.
* **Result:** Retrieval fails because Chunk 2 has no function header, and Chunk 1 has incomplete logic.

### ✅ AST Approach (Recommended)
> *Cuts based on Node boundaries.*

* **Chunk 1 (Class Context):** `class UserProcessor:` + Class Docstring + `__init__` method.
* **Chunk 2 (Method A):** `def process_data(self):` (Complete function body).
* **Chunk 3 (Method B):** `def save_to_db(self):` (Complete function body).
* **Result:** Every chunk is syntactically valid and logically complete.

---

## 5. Metadata Strategy

Since we are parsing the AST, we can extract high-quality metadata for the Vector Database automatically:

| Metadata Field | Source in AST | Purpose |
| :--- | :--- | :--- |
| `node_type` | `type(node).__name__` | Filter by "function" vs "class" |
| `name` | `node.name` | Search by specific function name |
| `parent_class` | Parent Node in traversal | Link methods to their classes |
| `args` | `node.args` | Search by parameter names |
| `docstring` | `ast.get_docstring(node)` | Pure semantic summary |

---

## 6. Implementation Blueprint (Python)

To implement this, you would move away from simple string manipulation and use the `ast` library.

```python
import ast

def chunk_file_via_ast(file_content, filename):
    tree = ast.parse(file_content)
    chunks = []
    
    for node in tree.body:
        # Handle Functions
        if isinstance(node, ast.FunctionDef):
            # Extract full source segment of this function
            func_source = ast.get_source_segment(file_content, node)
            chunks.append({
                "type": "function",
                "name": node.name,
                "content": func_source,
                "line_start": node.lineno
            })
            
        # Handle Classes
        elif isinstance(node, ast.ClassDef):
            # Option: Iterate deeper into class body to extract methods
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                     # ... Extract method ...
                     pass
                     
    return chunks