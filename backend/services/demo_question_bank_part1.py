"""Demonstration question bank (Subjects 1-3: Python, DBMS, Mathematics)."""

from typing import Any

SUBJECTS_PART_1: list[dict[str, Any]] = [
    {
        "name": "Python Programming",
        "description": "Demonstration subject covering core Python syntax, data structures, functions, and object-oriented programming.",
        "academic_level": "Undergraduate",
        "is_demo": True,
        "topics": [
            {
                "name": "Variables, Data Types, and Control Flow",
                "description": "Python variables, built-in scalar/sequence types, conditionals, and loops.",
                "difficulty_level": "Beginner",
                "sequence_order": 1,
                "prerequisites": [],
                "questions": [
                    # Beginner (5)
                    ("Beginner", "Which Python data type is immutable?", "list", "dict", "tuple", "set", "C", "Tuples cannot be modified after creation, whereas lists, dicts, and sets are mutable."),
                    ("Beginner", "What is the output of type(3.0) in Python?", "<class 'int'>", "<class 'float'>", "<class 'decimal'>", "<class 'str'>", "B", "A numeric literal with a decimal point creates a float object in Python."),
                    ("Beginner", "Which keyword starts a conditional branch after an if statement?", "elseif", "elif", "else if", "when", "B", "Python uses elif as the keyword for additional conditional branches."),
                    ("Beginner", "What does the range(3) function yield when iterated?", "1, 2, 3", "0, 1, 2", "0, 1, 2, 3", "1, 2", "B", "range(n) starts at 0 by default and stops before n, yielding 0, 1, 2."),
                    ("Beginner", "Which operator performs integer floor division in Python?", "/", "//", "%", "**", "B", "The // operator divides two numbers and rounds down to the nearest integer."),
                    # Intermediate (5)
                    ("Intermediate", "What is the result of bool([]) and bool([0]) in Python?", "True and True", "False and True", "False and False", "True and False", "B", "An empty list [] is falsy, whereas any non-empty list such as [0] is truthy."),
                    ("Intermediate", "What does the continue statement do inside a for loop?", "Exits the entire loop immediately", "Skips the rest of the current iteration and moves to the next", "Restarts the loop from index 0", "Raises StopIteration", "B", "continue skips remaining statements in the current loop iteration and advances to the next item."),
                    ("Intermediate", "What is the output of 'python'[1:4]?", "'pyt'", "'yth'", "'ytho'", "'tho'", "B", "String slicing s[1:4] includes indices 1, 2, and 3, producing 'yth'."),
                    ("Intermediate", "When does an else clause attached to a Python for loop execute?", "Only if the loop raises an exception", "Only if the loop terminates normally without hitting break", "Only when the iterable is empty", "On every iteration", "B", "A for-else block runs its else branch only if the loop completes without executing a break."),
                    ("Intermediate", "Which expression checks value equality rather than object identity?", "a is b", "a == b", "id(a) == id(b)", "a in b", "B", "== compares object values, while 'is' checks whether two variables reference the exact same object."),
                    # Advanced (5)
                    ("Advanced", "Why can 'a = b = []' cause unexpected behavior when mutating 'a'?", "Lists cannot be chained during assignment", "Both names reference the same underlying list object", "Python copies lists lazily only on deletion", "The assignment raises a TypeError at runtime", "B", "Chained assignment binds both variables to the identical list reference, so mutating one affects the other."),
                    ("Advanced", "What is the output of [x * 2 for x in range(4) if x % 2 == 1]?", "[0, 2, 4, 6]", "[2, 6]", "[1, 3]", "[0, 4]", "B", "Only odd values 1 and 3 pass the filter, and multiplying by 2 produces [2, 6]."),
                    ("Advanced", "What distinguishes a generator expression (x for x in seq) from a list comprehension?", "Generators evaluate lazily one item at a time", "Generators store all elements twice in memory", "List comprehensions cannot filter elements", "Generators only work with integers", "A", "Generator expressions produce items lazily on demand without allocating the entire list in memory."),
                    ("Advanced", "What happens when modifying a dictionary's keys while iterating directly over it?", "Python silently ignores new keys", "Python raises a RuntimeError", "Python sorts the keys automatically", "The loop skips every second key", "B", "Changing dictionary size during iteration raises RuntimeError: dictionary changed size during iteration."),
                    ("Advanced", "In Python 3.11, what does the walrus operator (:=) accomplish?", "Compares memory addresses", "Assigns a value to a variable as part of an expression", "Performs bitwise XOR assignment", "Declares a constant variable", "B", "The assignment expression operator := binds a variable while returning its value inside an expression."),
                ],
            },
            {
                "name": "Functions, Scope, and Data Structures",
                "description": "User-defined functions, LEGB scope, lists, sets, dictionaries, and recursion.",
                "difficulty_level": "Intermediate",
                "sequence_order": 2,
                "prerequisites": ["Variables, Data Types, and Control Flow"],
                "questions": [
                    # Beginner (5)
                    ("Beginner", "Which keyword defines a function in Python?", "function", "func", "def", "lambda_def", "C", "Standard named functions in Python are declared using the def keyword."),
                    ("Beginner", "What value does a Python function return if it has no return statement?", "0", "False", "None", "An empty string", "C", "Functions without an explicit return statement automatically return None."),
                    ("Beginner", "Which data structure stores unique unordered elements with fast membership testing?", "list", "tuple", "set", "string", "C", "A set stores distinct hashable items and supports O(1) average-time membership lookups."),
                    ("Beginner", "How do you safely retrieve a key from a dictionary with a fallback if missing?", "d.find(key, default)", "d.get(key, default)", "d[key, default]", "d.fetch(key)", "B", "dict.get(key, default) returns the associated value or the fallback without raising KeyError."),
                    ("Beginner", "What is a base case in a recursive function?", "The first import statement", "The condition that stops further recursive calls", "The maximum call stack size", "A loop inside a function", "B", "A base case terminates recursion so the function does not recurse infinitely."),
                    # Intermediate (5)
                    ("Intermediate", "What does *args allow a Python function to accept?", "Keyword-only arguments as a tuple", "A variable number of positional arguments as a tuple", "Only list arguments", "Mandatory type annotations", "B", "*args packs extra positional arguments passed to the function into a tuple."),
                    ("Intermediate", "In Python's LEGB scope resolution rule, what does 'E' stand for?", "External", "Enclosing", "Evaluated", "Exception", "B", "LEGB stands for Local, Enclosing (nested function scopes), Global, and Built-in."),
                    ("Intermediate", "What is the average time complexity of checking 'key in my_dict'?", "O(n)", "O(log n)", "O(1)", "O(n log n)", "C", "Python dictionaries use hash tables, giving O(1) average-case lookup time."),
                    ("Intermediate", "Why are mutable objects like lists discouraged as default function parameter values?", "Python forbids list parameters", "The default list is created once at definition time and shared across calls", "Default lists are automatically converted to tuples", "They slow down garbage collection", "B", "Default argument objects are evaluated once when def executes, causing shared state between calls."),
                    ("Intermediate", "What does **kwargs collect inside a function definition?", "Positional arguments into a list", "Extra keyword arguments into a dictionary", "Global variables into a set", "Return values into a tuple", "B", "**kwargs captures arbitrary keyword arguments as key-value pairs in a dictionary."),
                    # Advanced (5)
                    ("Advanced", "What is a Python closure?", "A syntax error caused by missing colons", "An inner function that remembers variables from its enclosing scope after the outer function returns", "A class with private attributes", "A file handle closed automatically", "B", "Closures retain references to free variables from an enclosing lexical scope even after the outer call exits."),
                    ("Advanced", "What happens when a recursive function exceeds Python's recursion limit?", "Python converts it to iteration automatically", "Python raises RecursionError", "The OS restarts the interpreter", "The function returns None", "B", "Exceeding sys.getrecursionlimit() triggers a RecursionError to prevent a C stack overflow."),
                    ("Advanced", "How does shallow copying a nested list (list.copy()) differ from copy.deepcopy()?", "Shallow copy duplicates nested inner lists too", "Shallow copy duplicates only the outer container, sharing references to inner mutable objects", "deepcopy cannot copy dictionaries", "They behave identically on nested lists", "B", "Shallow copy creates a new outer list whose elements still alias the original nested objects."),
                    ("Advanced", "Which built-in decorator caches function return values by arguments?", "@staticmethod", "@functools.lru_cache", "@property", "@classmethod", "B", "functools.lru_cache memoizes deterministic function calls to avoid recomputing repeated inputs."),
                    ("Advanced", "What must an object implement to be usable as a dictionary key?", "__iter__ and __next__", "__hash__ and __eq__ with immutable hash semantics", "__len__ only", "__call__ only", "B", "Dictionary keys must be hashable, implementing consistent __hash__ and __eq__ methods."),
                ],
            },
            {
                "name": "Object-Oriented Programming and Exceptions",
                "description": "Classes, inheritance, polymorphism, encapsulation, and robust error handling.",
                "difficulty_level": "Advanced",
                "sequence_order": 3,
                "prerequisites": ["Functions, Scope, and Data Structures"],
                "questions": [
                    # Beginner (5)
                    ("Beginner", "Which special method initializes attributes when a new class instance is created?", "__start__", "__init__", "__new_obj__", "__create__", "B", "__init__ is the initializer method called automatically after an instance is constructed."),
                    ("Beginner", "What does the first parameter 'self' in an instance method represent?", "The parent class", "The current object instance", "A global module", "The return type", "B", "self binds to the specific instance on which the method is invoked."),
                    ("Beginner", "Which block catches exceptions raised inside a try block?", "catch", "except", "handle", "rescue", "B", "Python uses try ... except blocks to catch and handle exceptions."),
                    ("Beginner", "When does a finally block execute in Python exception handling?", "Only when an error occurs", "Only when no error occurs", "Always, whether an exception occurred or not", "Only if break is called", "C", "The finally clause always runs on exit from a try block, making it ideal for cleanup."),
                    ("Beginner", "What is inheritance in object-oriented programming?", "Deleting unused objects", "Creating a new class that reuses and extends an existing class", "Hiding syntax errors", "Converting integers to strings", "B", "Inheritance allows a subclass to inherit attributes and methods from a parent class."),
                    # Intermediate (5)
                    ("Intermediate", "What is the purpose of super() inside a subclass method?", "To terminate the program", "To call a method from the parent or next class in the MRO", "To make attributes read-only", "To bypass exception handling", "B", "super() delegates method calls according to the class Method Resolution Order (MRO)."),
                    ("Intermediate", "How does Python indicate an attribute is intended for internal class use by convention?", "Prefixing with a single underscore (_attr)", "Writing it in uppercase", "Wrapping it in brackets", "Using the private keyword", "A", "A leading single underscore signals internal use by convention without strict enforcement."),
                    ("Intermediate", "Why is 'except Exception:' preferred over bare 'except:'?", "Bare except cannot catch ValueError", "Bare except also catches SystemExit and KeyboardInterrupt", "except Exception is faster at arithmetic", "Bare except only works in Python 2", "B", "Bare except catches BaseException subclasses like KeyboardInterrupt, making clean interruption harder."),
                    ("Intermediate", "What does the @property decorator enable on a class?", "Static utility functions", "Accessing a method like an attribute with optional setter validation", "Multiple inheritance", "Automatic JSON serialization", "B", "@property exposes getter/setter logic while preserving simple attribute-access syntax."),
                    ("Intermediate", "What is polymorphism in Python OOP?", "Storing multiple types in a tuple", "Different classes implementing a shared interface or method name with specialized behavior", "Compiling code to bytecode", "Importing two modules at once", "B", "Polymorphism lets callers invoke the same method on objects of different classes seamlessly."),
                    # Advanced (5)
                    ("Advanced", "What algorithm does Python use to compute Method Resolution Order (MRO) in multiple inheritance?", "Depth-first left-to-right only", "C3 linearization", "Breadth-first random", "Topological reverse sort", "B", "Python uses C3 superclass linearization to produce a consistent, monotonic MRO."),
                    ("Advanced", "What two methods define the context manager protocol used by the 'with' statement?", "__open__ and __close__", "__enter__ and __exit__", "__start__ and __stop__", "__acquire__ and __free__", "B", "Context managers implement __enter__ for setup and __exit__ for guaranteed teardown."),
                    ("Advanced", "What happens when you define __slots__ on a Python class?", "Instances use a fixed attribute layout without a per-instance __dict__", "Methods become asynchronous", "Subclasses cannot override methods", "All attributes become class constants", "A", "__slots__ eliminates per-instance __dict__ allocation, saving memory and preventing arbitrary attributes."),
                    ("Advanced", "What is the difference between @classmethod and @staticmethod?", "@classmethod receives cls as first argument; @staticmethod receives no implicit class or instance", "@staticmethod can modify instance attributes directly", "@classmethod cannot be inherited", "There is no difference", "A", "@classmethod binds the class (cls), supporting factory constructors, whereas @staticmethod is a plain namespaced function."),
                    ("Advanced", "Why should custom domain exceptions inherit from Exception rather than BaseException?", "BaseException has no message attribute", "BaseException is reserved for interpreter-exit and system-level signals", "Exception skips stack traces", "BaseException cannot be raised", "B", "User-defined errors should subclass Exception so standard error handlers catch them without trapping KeyboardInterrupt or SystemExit."),
                ],
            },
        ],
    },
    {
        "name": "Database Management Systems",
        "description": "Demonstration subject covering relational modeling, SQL queries, joins, normalization, and transactions.",
        "academic_level": "Undergraduate",
        "is_demo": True,
        "topics": [
            {
                "name": "Relational Model and Keys",
                "description": "Relations, tuples, primary keys, foreign keys, and referential integrity constraints.",
                "difficulty_level": "Beginner",
                "sequence_order": 1,
                "prerequisites": [],
                "questions": [
                    # Beginner (5)
                    ("Beginner", "In a relational database, what is a row in a table formally called?", "Attribute", "Tuple", "Schema", "Domain", "B", "Each row in a relation represents a tuple, while columns represent attributes."),
                    ("Beginner", "What is the primary role of a Primary Key?", "To speed up text formatting", "To uniquely identify each row in a table without NULLs", "To encrypt passwords", "To duplicate records automatically", "B", "A primary key enforces entity integrity by uniquely identifying every record and forbidding NULL."),
                    ("Beginner", "What does a Foreign Key establish?", "A link between two tables enforcing referential integrity", "A backup file path", "A numeric sorting order", "A user login password", "A", "A foreign key references a primary or unique key in another (or same) table to maintain valid links."),
                    ("Beginner", "What does NULL represent in relational databases?", "Zero", "An empty string", "An unknown or missing value", "False", "C", "NULL signifies missing or unknown data and is distinct from zero or an empty string."),
                    ("Beginner", "Which integrity constraint ensures a foreign key value matches an existing referenced row?", "Domain integrity", "Referential integrity", "Concurrency integrity", "Physical integrity", "B", "Referential integrity prevents orphan references to nonexistent parent records."),
                    # Intermediate (5)
                    ("Intermediate", "How does a Candidate Key differ from a Superkey?", "A candidate key is a minimal superkey with no redundant attributes", "A superkey cannot contain more than one column", "Candidate keys allow duplicates", "They are unrelated concepts", "A", "Every candidate key is a superkey, but a candidate key contains no proper subset that is also unique."),
                    ("Intermediate", "What is a composite primary key?", "A primary key automatically generated as UUID", "A primary key formed by combining two or more columns", "A foreign key referencing two databases", "An encrypted string key", "B", "A composite key uses multiple columns together to uniquely identify a row."),
                    ("Intermediate", "What happens when a foreign key is configured with ON DELETE CASCADE?", "Deleting the parent row fails with an error", "Deleting the parent row automatically deletes matching child rows", "Child rows are converted to views", "The primary key is set to NULL", "B", "ON DELETE CASCADE propagates parent row deletion to dependent child rows."),
                    ("Intermediate", "Which constraint restricts column values to a valid range such as age >= 0?", "UNIQUE", "CHECK", "DEFAULT", "INDEX", "B", "A CHECK constraint enforces predicate rules on column values during inserts and updates."),
                    ("Intermediate", "In an ER diagram, how is a many-to-many relationship typically implemented in relational tables?", "By merging both tables into one column", "By creating an associative junction table with foreign keys to both tables", "By deleting one entity", "Using a single integer column", "B", "An intermediate junction table resolves many-to-many associations into two one-to-many relationships."),
                    # Advanced (5)
                    ("Advanced", "Why is a surrogate integer key often preferred over a natural key like email for foreign keys?", "Natural keys are forbidden by SQL", "Surrogate keys stay immutable even if user-facing attributes like email change", "Surrogate keys require no indexes", "Natural keys cannot be indexed", "B", "Immutable surrogate keys avoid cascading updates across dependent tables when business data changes."),
                    ("Advanced", "What distinguishes a Weak Entity from a Strong Entity?", "A weak entity lacks a primary key of its own and depends on an owner entity via an identifying relationship", "A weak entity has fewer than three columns", "A weak entity cannot participate in queries", "Strong entities cannot have foreign keys", "A", "Weak entities rely on a partial key combined with an owner entity's primary key for identification."),
                    ("Advanced", "In SQL three-valued logic, what does 'NULL = NULL' evaluate to?", "TRUE", "FALSE", "UNKNOWN", "0", "C", "Comparing anything to NULL with '=' yields UNKNOWN; IS NULL must be used instead."),
                    ("Advanced", "What is the key difference between ON DELETE RESTRICT and ON DELETE SET NULL?", "RESTRICT blocks parent deletion while children exist; SET NULL clears the child's foreign key", "SET NULL deletes child rows", "RESTRICT deletes the parent silently", "Both drop the child table", "A", "RESTRICT rejects parent deletion if referenced, while SET NULL preserves child rows with NULL FKs."),
                    ("Advanced", "Which relational algebra operation combines tuples from two relations based on a matching condition?", "Projection", "Selection", "Join", "Set difference", "C", "Join pairs tuples from two relations that satisfy a join predicate."),
                ],
            },
            {
                "name": "SQL Queries and Joins",
                "description": "SELECT filtering, aggregation, GROUP BY/HAVING, joins, and subqueries.",
                "difficulty_level": "Intermediate",
                "sequence_order": 2,
                "prerequisites": ["Relational Model and Keys"],
                "questions": [
                    # Beginner (5)
                    ("Beginner", "Which SQL keyword removes duplicate rows from a SELECT result?", "UNIQUE", "DISTINCT", "FILTER", "ONLY", "B", "SELECT DISTINCT eliminates duplicate result rows."),
                    ("Beginner", "Which clause sorts query results in ascending or descending order?", "GROUP BY", "SORT BY", "ORDER BY", "ALIGN BY", "C", "ORDER BY specifies result ordering (ASC by default, DESC for descending)."),
                    ("Beginner", "Which aggregate function counts the number of rows matching a query?", "SUM()", "TOTAL()", "COUNT()", "ROWS()", "C", "COUNT(*) counts matching rows, while COUNT(col) counts non-NULL values in col."),
                    ("Beginner", "Which SQL command adds new rows to an existing table?", "ADD INTO", "INSERT INTO", "CREATE ROW", "APPEND", "B", "INSERT INTO inserts new records into a table."),
                    ("Beginner", "What does a WHERE clause do in a SELECT statement?", "Groups rows for aggregation", "Filters individual rows before grouping", "Renames output columns", "Deletes indexes", "B", "WHERE applies row-level predicates prior to grouping and projection."),
                    # Intermediate (5)
                    ("Intermediate", "How does HAVING differ from WHERE?", "HAVING filters groups after GROUP BY; WHERE filters rows before grouping", "WHERE only works with numbers", "HAVING cannot use COUNT()", "They are completely interchangeable", "A", "WHERE evaluates individual rows before aggregation, whereas HAVING filters grouped aggregates."),
                    ("Intermediate", "What does an INNER JOIN return?", "All rows from the left table regardless of match", "Only rows that have matching keys in both tables", "The Cartesian product without filtering", "Only unmatched rows", "B", "INNER JOIN includes only pairs of rows satisfying the join condition."),
                    ("Intermediate", "What does a LEFT JOIN return when a left row has no match in the right table?", "The left row is dropped", "The left row is kept with NULLs for right-table columns", "An SQL error is raised", "It duplicates the previous row", "B", "LEFT OUTER JOIN preserves all left-table rows, filling unmatched right columns with NULL."),
                    ("Intermediate", "What is the difference between UNION and UNION ALL?", "UNION removes duplicate rows; UNION ALL keeps all rows", "UNION ALL sorts faster and drops NULLs", "UNION only combines one column", "UNION ALL requires foreign keys", "A", "UNION deduplicates combined result sets, whereas UNION ALL concatenates results without deduplication."),
                    ("Intermediate", "Which SQL clause restricts the maximum number of returned rows in PostgreSQL?", "TOP", "LIMIT", "TAKE", "MAXROWS", "B", "PostgreSQL uses LIMIT (and optional OFFSET) to paginate or cap result rows."),
                    # Advanced (5)
                    ("Advanced", "What is a correlated subquery?", "A query that runs without any FROM clause", "An inner query that references columns from the outer query and executes per candidate row", "A query joined to itself with UNION", "A query stored as a trigger", "B", "A correlated subquery depends on values from the outer query row being evaluated."),
                    ("Advanced", "Why can putting a right-table filter in WHERE turn a LEFT JOIN into an INNER JOIN?", "WHERE rejects rows where right-table columns are NULL", "LEFT JOIN ignores WHERE completely", "SQL rewrites all queries to INNER JOIN", "NULL values equal zero in WHERE", "A", "Filtering on right.col = 'x' in WHERE eliminates unmatched rows where right.col is NULL."),
                    ("Advanced", "What is the key advantage of a Common Table Expression (WITH cte AS ...)?", "It bypasses transaction locks", "It improves readability and enables recursive queries cleanly", "It permanently stores data on disk", "It disables query planning", "B", "CTEs modularize complex queries and support WITH RECURSIVE for hierarchical traversal."),
                    ("Advanced", "How do SQL window functions (e.g., RANK() OVER (...)) differ from GROUP BY?", "Window functions collapse rows into one row per group", "Window functions compute aggregates across partitions without collapsing individual rows", "Window functions cannot use ORDER BY", "GROUP BY does not support SUM()", "B", "Window functions retain every input row while calculating values across a defined window frame."),
                    ("Advanced", "In PostgreSQL, what does COALESCE(a, b, 'fallback') return?", "The largest value", "The first non-NULL expression from left to right", "A concatenated string", "TRUE if all arguments match", "B", "COALESCE evaluates arguments in order and returns the first non-NULL value."),
                ],
            },
            {
                "name": "Normalization, Transactions, and Indexing",
                "description": "Normal forms (1NF-3NF/BCNF), ACID properties, concurrency, and B-Tree indexes.",
                "difficulty_level": "Advanced",
                "sequence_order": 3,
                "prerequisites": ["SQL Queries and Joins"],
                "questions": [
                    # Beginner (5)
                    ("Beginner", "What is the primary goal of database normalization?", "To maximize duplicate data", "To reduce data redundancy and prevent update anomalies", "To remove all primary keys", "To disable joins", "B", "Normalization organizes tables to eliminate redundant storage and insertion/update/deletion anomalies."),
                    ("Beginner", "What does the 'A' in ACID transactions stand for?", "Availability", "Atomicity", "Authorization", "Aggregation", "B", "Atomicity guarantees that a transaction executes all-or-nothing."),
                    ("Beginner", "Which SQL command permanently saves changes made inside a transaction?", "SAVE", "COMMIT", "FINALIZE", "APPLY", "B", "COMMIT persists all operations of the current transaction durably."),
                    ("Beginner", "Which SQL command undoes uncommitted changes in an active transaction?", "UNDO", "ROLLBACK", "REVERT", "CANCEL", "B", "ROLLBACK aborts the transaction and restores the prior consistent state."),
                    ("Beginner", "What is the main purpose of a database index?", "To encrypt table rows", "To speed up data retrieval queries on indexed columns", "To replace foreign keys", "To compress images", "B", "Indexes provide fast lookup structures (commonly B-Trees) at the cost of extra write overhead."),
                    # Intermediate (5)
                    ("Intermediate", "What does First Normal Form (1NF) require?", "No transitive dependencies", "Atomic (indivisible) column values and no repeating groups", "Every non-key column is NULL", "Only one table per database", "B", "1NF requires each attribute cell to hold a single atomic value rather than nested lists."),
                    ("Intermediate", "What additional condition does Second Normal Form (2NF) enforce over 1NF?", "No partial dependencies of non-key attributes on part of a composite key", "All tables must have at least 5 columns", "No foreign keys allowed", "Every column must be indexed", "A", "2NF eliminates partial dependencies where a non-key attribute depends on only part of a composite candidate key."),
                    ("Intermediate", "What does Third Normal Form (3NF) eliminate?", "Primary keys", "Transitive dependencies of non-key attributes on the primary key", "All joins", "Duplicate indexes", "B", "In 3NF, non-key attributes depend directly on the key and not through another non-key attribute."),
                    ("Intermediate", "Which ACID property ensures concurrent transactions do not corrupt each other's intermediate state?", "Atomicity", "Consistency", "Isolation", "Durability", "C", "Isolation prevents transactions from observing uncommitted or inconsistent interleaved effects."),
                    ("Intermediate", "What is a trade-off of creating too many indexes on a write-heavy table?", "SELECT queries always become slower", "INSERT, UPDATE, and DELETE operations become slower because every index must be updated", "Primary keys stop working", "Transactions lose durability", "B", "Maintaining extra indexes adds write amplification and storage overhead on every modification."),
                    # Advanced (5)
                    ("Advanced", "How is Boyce-Codd Normal Form (BCNF) stricter than 3NF?", "In BCNF, every non-trivial functional dependency X -> Y requires X to be a superkey", "BCNF forbids foreign keys", "BCNF allows partial dependencies", "3NF allows repeating groups", "A", "BCNF eliminates remaining anomalies when overlapping candidate keys exist by requiring every determinant to be a superkey."),
                    ("Advanced", "What concurrency anomaly occurs when a transaction reads data written by another uncommitted transaction that later rolls back?", "Phantom read", "Dirty read", "Lost update", "Deadlock", "B", "A dirty read exposes uncommitted changes that may never be finalized."),
                    ("Advanced", "How does PostgreSQL implement multi-version concurrency control (MVCC) for reads and writes?", "By locking the entire database on every SELECT", "Readers see a consistent snapshot without blocking writers, and writers do not block readers", "By storing all tables in memory only", "By disabling transactions", "B", "MVCC maintains tuple versions so readers access snapshots concurrently without blocking write operations."),
                    ("Advanced", "Why might a B-Tree index on (last_name, first_name) NOT be used for a query filtering only by first_name?", "B-Tree indexes do not support strings", "Composite B-Tree indexes follow the leftmost prefix rule", "PostgreSQL only indexes integers", "first_name cannot be sorted", "B", "A composite B-Tree is ordered primarily by its leading column(s), so filtering without the leftmost prefix limits index usability."),
                    ("Advanced", "What causes a database deadlock?", "A table exceeding 1,000 rows", "Two or more transactions waiting cyclically for locks held by one another", "Running SELECT without WHERE", "Using BIGINT instead of INT", "B", "A deadlock arises from a circular lock-wait dependency, which the DBMS resolves by aborting one victim transaction."),
                ],
            },
        ],
    },
    {
        "name": "Mathematics",
        "description": "Demonstration subject covering linear algebra, differential calculus, optimization, and probability.",
        "academic_level": "Undergraduate",
        "is_demo": True,
        "topics": [
            {
                "name": "Linear Algebra Foundations",
                "description": "Vectors, matrices, dot products, eigenvalues, and linear systems.",
                "difficulty_level": "Beginner",
                "sequence_order": 1,
                "prerequisites": [],
                "questions": [
                    # Beginner (5)
                    ("Beginner", "What is the dot product of vectors [1, 2] and [3, 4]?", "10", "11", "14", "7", "B", "Dot product = (1*3) + (2*4) = 3 + 8 = 11."),
                    ("Beginner", "What is the shape of the product of a (2 x 3) matrix and a (3 x 4) matrix?", "3 x 3", "2 x 4", "4 x 2", "2 x 3", "B", "Multiplying an (m x n) matrix by an (n x p) matrix yields an (m x p) matrix, here 2 x 4."),
                    ("Beginner", "What is the determinant of the 2x2 identity matrix [[1, 0], [0, 1]]?", "0", "1", "2", "-1", "B", "det(I) = (1*1) - (0*0) = 1."),
                    ("Beginner", "Two non-zero vectors are orthogonal when their dot product equals:", "1", "-1", "0", "Their product of norms", "C", "When dot(u, v) = |u||v|cos(theta) = 0, cos(theta) = 0 so the angle is 90 degrees."),
                    ("Beginner", "What is the transpose of a 3 x 2 matrix?", "A 3 x 2 matrix", "A 2 x 3 matrix", "A 3 x 3 matrix", "A 1 x 6 matrix", "B", "Transposing swaps rows and columns, turning an m x n matrix into n x m."),
                    # Intermediate (5)
                    ("Intermediate", "When does a square matrix A have an inverse A^(-1)?", "Whenever all entries are positive", "If and only if its determinant is non-zero", "Only when it is symmetric", "Whenever its trace is zero", "B", "A square matrix is invertible (non-singular) iff det(A) != 0."),
                    ("Intermediate", "What is the L2 (Euclidean) norm of vector [3, 4]?", "7", "5", "25", "12", "B", "||v||_2 = sqrt(3^2 + 4^2) = sqrt(9 + 16) = 5."),
                    ("Intermediate", "What does the rank of a matrix measure?", "The largest entry in the matrix", "The number of linearly independent rows or columns", "The sum of diagonal entries", "The number of zero entries", "B", "Matrix rank equals the dimension of its column space (and row space)."),
                    ("Intermediate", "If A is an n x n matrix and A v = lambda v for non-zero v, what are v and lambda?", "Singular value and trace", "Eigenvector and eigenvalue", "Pivot and cofactor", "Gradient and Hessian", "B", "An eigenvector v is only scaled by factor lambda (its eigenvalue) under transformation A."),
                    ("Intermediate", "Why is cosine similarity bounded between -1 and 1?", "Because cosine values for any angle lie in [-1, 1]", "Because vector lengths must equal 1", "Because matrices are always positive", "Because dot products are always positive", "A", "Cosine similarity divides the dot product by ||u|| ||v||, giving cos(theta) in [-1, 1]."),
                    # Advanced (5)
                    ("Advanced", "What property holds for eigenvalues of any real symmetric matrix?", "They are always purely imaginary", "They are all real, and eigenvectors for distinct eigenvalues are orthogonal", "They are always equal to 1", "They cannot be zero", "B", "By the spectral theorem, real symmetric matrices have real eigenvalues and an orthonormal eigenbasis."),
                    ("Advanced", "In Singular Value Decomposition (SVD), A = U Sigma V^T, what are U and V?", "Upper triangular matrices", "Orthogonal matrices", "Diagonal matrices", "Singular vectors with zero norm", "B", "Both U and V have orthonormal columns (orthogonal matrices for real A)."),
                    ("Advanced", "What happens when a linear regression feature matrix X has perfectly collinear columns?", "X^T X becomes singular (non-invertible)", "Gradient descent always diverges to zero", "The number of rows doubles", "The intercept becomes 1", "A", "Collinear features reduce column rank, making X^T X singular with determinant 0."),
                    ("Advanced", "What does the condition number of an invertible matrix indicate?", "The number of non-zero elements", "Sensitivity of linear system solutions Ax = b to small perturbations in b or A", "The determinant sign", "Memory usage in bytes", "B", "A high condition number signals an ill-conditioned matrix where tiny input errors cause large solution swings."),
                    ("Advanced", "Which matrix decomposition factors a symmetric positive-definite matrix into L L^T?", "QR decomposition", "Cholesky decomposition", "LU with pivoting", "Jordan normal form", "B", "Cholesky decomposition uniquely factors symmetric positive-definite matrices into a lower triangular L and L^T."),
                ],
            },
            {
                "name": "Differential Calculus and Optimization",
                "description": "Derivatives, chain rule, partial derivatives, gradients, and gradient descent.",
                "difficulty_level": "Intermediate",
                "sequence_order": 2,
                "prerequisites": ["Linear Algebra Foundations"],
                "questions": [
                    # Beginner (5)
                    ("Beginner", "What is the derivative of f(x) = x^3 with respect to x?", "x^2", "3x^2", "3x", "x^4 / 4", "B", "By the power rule, d/dx(x^n) = n * x^(n-1), giving 3x^2."),
                    ("Beginner", "What is the derivative of a constant function f(x) = 7?", "7", "1", "0", "7x", "C", "A constant function has zero rate of change everywhere, so its derivative is 0."),
                    ("Beginner", "What does the first derivative f'(x) represent geometrically?", "Area under the curve", "Slope of the tangent line to f at x", "Maximum y-intercept", "Length of the curve", "B", "f'(x) gives the instantaneous rate of change or tangent slope at x."),
                    ("Beginner", "If f'(x) = 0 and f''(x) > 0 at x = c, what is c?", "A local maximum", "A local minimum", "An asymptote", "A discontinuity", "B", "Positive second derivative indicates upward concavity, so a stationary point is a local minimum."),
                    ("Beginner", "What is the derivative of e^x?", "x * e^(x-1)", "e^x", "ln(x)", "1 / x", "B", "The exponential function e^x is its own derivative."),
                    # Intermediate (5)
                    ("Intermediate", "Which rule differentiates a composite function f(g(x))?", "Product rule", "Quotient rule", "Chain rule", "L'Hopital's rule", "C", "The chain rule states d/dx f(g(x)) = f'(g(x)) * g'(x)."),
                    ("Intermediate", "In multivariable calculus, what direction does the gradient vector nabla f(x) point?", "Direction of steepest decrease", "Direction of steepest ascent", "Parallel to level curves", "Always toward the origin", "B", "The gradient points in the direction of greatest rate of increase of f."),
                    ("Intermediate", "How does gradient descent update parameter w using learning rate eta and loss L?", "w = w + eta * dL/dw", "w = w - eta * dL/dw", "w = w * eta", "w = dL/dw / eta", "B", "To minimize L, gradient descent steps opposite the gradient: w <- w - eta * grad(L)."),
                    ("Intermediate", "What is the partial derivative of f(x, y) = 3x^2 + 2xy with respect to x?", "6x + 2y", "6x + 2x", "2x", "3x^2 + 2", "A", "Treating y as constant, d/dx(3x^2 + 2xy) = 6x + 2y."),
                    ("Intermediate", "What typically happens in gradient descent if the learning rate is far too large?", "Training converges in one step always", "Updates overshoot the minimum and the loss can oscillate or diverge", "The gradient becomes zero", "Overfitting is impossible", "B", "Excessively large steps jump past the valley walls, causing instability or divergence."),
                    # Advanced (5)
                    ("Advanced", "Why are convex objective functions desirable in optimization?", "Every local minimum is also a global minimum", "They never require derivatives", "They always have negative gradients", "They have infinitely many disconnected minima", "A", "Convexity guarantees that any stationary local minimum is globally optimal."),
                    ("Advanced", "What matrix contains all second-order partial derivatives of a scalar function f(x)?", "Jacobian matrix", "Hessian matrix", "Identity matrix", "Covariance matrix", "B", "The Hessian H_ij = d^2 f / (dx_i dx_j) captures local curvature."),
                    ("Advanced", "Why is the chain rule central to training neural networks via backpropagation?", "It converts classification to clustering", "It efficiently propagates loss gradients backward layer by layer", "It eliminates activation functions", "It avoids matrix multiplication", "B", "Backpropagation applies the multivariable chain rule recursively from output loss to each layer's weights."),
                    ("Advanced", "What characterizes a saddle point of a smooth multivariable function?", "All eigenvalues of the Hessian are strictly positive", "Gradient is zero, while the Hessian has both positive and negative eigenvalues", "Function is discontinuous there", "Gradient is infinite", "B", "At a saddle point, the function curves upward in some directions and downward in others."),
                    ("Advanced", "How does L2 regularization (lambda * ||w||^2) modify the gradient of loss L(w)?", "Adds 2 * lambda * w to the gradient, shrinking weights toward zero", "Removes the bias term", "Sets all gradients to 1", "Replaces derivatives with integrals", "A", "Adding lambda ||w||^2 contributes 2 * lambda * w to the gradient, penalizing large weights."),
                ],
            },
            {
                "name": "Probability and Statistics",
                "description": "Probability axioms, Bayes' theorem, distributions, expectation, and variance.",
                "difficulty_level": "Advanced",
                "sequence_order": 3,
                "prerequisites": ["Differential Calculus and Optimization"],
                "questions": [
                    # Beginner (5)
                    ("Beginner", "What is the sum of probabilities of all mutually exclusive outcomes in a sample space?", "0", "0.5", "1", "Infinite", "C", "By probability axioms, P(S) = 1 across the entire sample space."),
                    ("Beginner", "If a fair six-sided die is rolled once, what is the probability of rolling an even number?", "1/6", "1/3", "1/2", "2/3", "C", "Three outcomes {2, 4, 6} out of six are even, so P = 3/6 = 1/2."),
                    ("Beginner", "Which measure of central tendency is least sensitive to extreme outliers?", "Arithmetic mean", "Median", "Range", "Variance", "B", "The median depends on middle order rank rather than outlier magnitudes."),
                    ("Beginner", "What is the relationship between variance and standard deviation?", "Standard deviation is the square of variance", "Standard deviation is the square root of variance", "They are always equal", "Variance is always smaller than 1", "B", "Standard deviation sigma = sqrt(Var(X)), putting spread back in original units."),
                    ("Beginner", "When two events A and B are independent, what is P(A and B)?", "P(A) + P(B)", "P(A) * P(B)", "P(A) / P(B)", "0", "B", "Independence means P(A intersect B) = P(A) * P(B)."),
                    # Intermediate (5)
                    ("Intermediate", "What does Bayes' Theorem compute?", "P(A | B) = P(B | A) * P(A) / P(B)", "P(A | B) = P(A) + P(B)", "P(A | B) = P(A) / P(B)", "P(A | B) = 1 - P(A)", "A", "Bayes' Theorem updates prior belief P(A) with likelihood P(B|A) normalized by evidence P(B)."),
                    ("Intermediate", "What is the expected value E[X] of a fair coin toss coded as Heads=1, Tails=0?", "0", "0.5", "1", "2", "B", "E[X] = 1*(0.5) + 0*(0.5) = 0.5."),
                    ("Intermediate", "Which distribution models the number of successes in n independent Bernoulli trials?", "Normal distribution", "Binomial distribution", "Uniform distribution", "Exponential distribution", "B", "Binomial(n, p) counts total successes across n independent trials with success probability p."),
                    ("Intermediate", "In a normal distribution, approximately what percentage of values lie within +/- 1 standard deviation of the mean?", "50%", "68%", "95%", "99.7%", "B", "The empirical rule gives ~68% within 1 sigma, ~95% within 2 sigma, and ~99.7% within 3 sigma."),
                    ("Intermediate", "What does zero covariance between two random variables guarantee?", "They have no linear relationship, though a nonlinear relationship could still exist", "They are guaranteed to be independent", "Both variables have mean 0", "Both variables are identical", "A", "Zero covariance implies zero linear correlation, not necessarily full statistical independence."),
                    # Advanced (5)
                    ("Advanced", "What does the Central Limit Theorem state about sample means for large n?", "The sample mean approaches a normal distribution regardless of the population shape (given finite variance)", "The population itself becomes normal", "Variance increases linearly with n", "Median equals mode always", "A", "With finite variance, standardized sums/means of i.i.d. variables converge in distribution to Normal."),
                    ("Advanced", "For a random variable X, what does Var(aX + b) equal?", "a * Var(X) + b", "a^2 * Var(X)", "a * Var(X)", "Var(X) + b^2", "B", "Shifting by constant b leaves variance unchanged, while scaling by a scales variance by a^2."),
                    ("Advanced", "What does Maximum Likelihood Estimation (MLE) seek?", "Parameters that minimize dataset size", "Parameters that maximize the probability of observing the given data", "Zero variance in features", "Unbiased estimators only", "B", "MLE chooses model parameters theta maximizing the likelihood L(theta | data)."),
                    ("Advanced", "Why do high-dimensional spaces suffer from the curse of dimensionality for distance-based models?", "Data points become increasingly sparse and relative distances between points concentrate", "Dot products turn negative", "Standard deviation becomes zero", "SQL databases cannot store > 3 columns", "A", "Volume grows exponentially with dimension, making nearest vs farthest distances converge and data sparse."),
                    ("Advanced", "In hypothesis testing, what is a Type I error?", "Failing to reject a false null hypothesis", "Rejecting a true null hypothesis (false positive)", "Using too large a sample", "Calculating median instead of mean", "B", "Type I error occurs when the null hypothesis is wrongly rejected despite being true (rate alpha)."),
                ],
            },
        ],
    },
]
