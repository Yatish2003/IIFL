import { useCallback, useEffect, useState } from "react";
import EntryForm from "./components/EntryForm.jsx";
import EntryList from "./components/EntryList.jsx";
import EntryDetail from "./components/EntryDetail.jsx";

const MAX_TEXT_LENGTH = 8000;

function errorMessage(err, fallback) {
  if (typeof err === "string" && err) return err;
  return fallback;
}

export default function App() {
  const [entries, setEntries] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(false);
  const [listError, setListError] = useState("");
  const [formError, setFormError] = useState("");

  const loadEntries = useCallback(async () => {
    setListError("");
    try {
      const resp = await fetch("/entries");
      if (!resp.ok) {
        throw new Error("Could not load saved entries.");
      }
      const data = await resp.json();
      setEntries(data);
    } catch (err) {
      setListError(errorMessage(err.message, "Could not load saved entries."));
    }
  }, []);

  useEffect(() => {
    loadEntries();
  }, [loadEntries]);

  async function handleSubmit(text) {
    setFormError("");
    setLoading(true);
    try {
      const resp = await fetch("/entries", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const detail = data.detail;
        const message =
          typeof detail === "string"
            ? detail
            : "Request failed. Check the backend and try again.";
        throw new Error(message);
      }
      setSelected(data);
      await loadEntries();
    } catch (err) {
      setFormError(errorMessage(err.message, "Request failed."));
    } finally {
      setLoading(false);
    }
  }

  async function handleSelect(id) {
    setFormError("");
    setListError("");
    try {
      const resp = await fetch(`/entries/${id}`);
      if (!resp.ok) {
        throw new Error("Could not load that entry.");
      }
      setSelected(await resp.json());
    } catch (err) {
      setListError(errorMessage(err.message, "Could not load that entry."));
    }
  }

  return (
    <main className="app">
      <h1>AI Content Assistant</h1>
      <p className="lede">
        Paste a note, draft, or transcript. The assistant stores a summary and
        three tags.
      </p>

      {selected ? (
        <EntryDetail entry={selected} onBack={() => setSelected(null)} />
      ) : (
        <>
          <EntryForm
            maxLength={MAX_TEXT_LENGTH}
            loading={loading}
            error={formError}
            onSubmit={handleSubmit}
          />
          {listError ? <div className="error">{listError}</div> : null}
          <EntryList entries={entries} onSelect={handleSelect} />
        </>
      )}
    </main>
  );
}
