# Housing data project (FDA I)

Question: where in the United States is a home still affordable on a finance
salary, and what does it cost to live there?

Rules for every task in this folder:

- Save every downloaded file under data_raw/ exactly as the server sent it,
  with the date of the pull in the file name, and never edit a raw file.
- Keep data_raw/manifest.csv with one row per file: file name, URL, time of
  the pull, size in bytes, SHA-256 hash, and row count.
- After every pull, report the number of rows and columns, then a short
  table with one line per column: its name, its type in plain words (text,
  whole number, decimal, date), and one example value. Do not print rows
  unless I ask for them.
- Compute every number by running code, never from memory. Answer in plain
  sentences, and do not paste code into your reply.
- Identifier columns (FIPS codes, zip codes, account numbers) are text. Keep
  their leading zeros.
- If something I ask for is missing or unclear, ask before guessing. Do not
  invent files, columns, or URLs.
