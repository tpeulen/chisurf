# FRET modelling over HTTP

`api/router.py` is a FastAPI application. It runs alone or as a part of a larger one. Docking has no route here: use
`csc fret imp` or the RPC methods `fret.*`.

## Launching the Web Service
Start the API locally using `uvicorn`:
```bash
uvicorn chisurf.plugins.modelling.fret.api:app --host 127.0.0.1 --port 8000 --reload
```
You can view the interactive documentation at `http://127.0.0.1:8000/docs`.

## Endpoints

### `POST /fret/info`
Parse and summarize an `fps.json` file.
- **Request Body**: `InfoRequest`
- **Response**: `InfoResponse`

### `POST /fret/screen`
Screen structure library files.
- **Request Body**: `ScreenRequest`

### `POST /fret/evaluate`
Evaluate structure/trajectory parameters using OLGA evaluators.
- **Request Body**: `EvaluateRequest`

### `POST /fret/select-pairs`
Select informative FRET pairs from ensemble structure files.
- **Request Body**: `PairSelectRequest`
