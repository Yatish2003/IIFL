import { useState } from "react";

export default function EntryForm({ maxLength, loading, error, onSubmit }) {
  const [text, setText] = useState("");
  const overLimit = text.length > maxLength;
  const disabled = loading || !text.trim() || overLimit;

  function handleSubmit(event) {
    event.preventDefault();
    if (disabled) return;
    onSubmit(text);
  }

  return (
    <form onSubmit={handleSubmit}>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Paste your text here…"
        disabled={loading}
      />
      <div className="form-row">
        <span className={overLimit ? "counter over" : "counter"}>
          {text.length} / {maxLength}
        </span>
        <button type="submit" disabled={disabled}>
          {loading ? "Summarizing…" : "Summarize"}
        </button>
      </div>
      {error ? <div className="error">{error}</div> : null}
    </form>
  );
}
