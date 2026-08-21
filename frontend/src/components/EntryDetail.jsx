function formatTime(iso) {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function EntryDetail({ entry, onBack }) {
  return (
    <section className="detail">
      <button className="linkish" type="button" onClick={onBack}>
        ← Back to list
      </button>
      <h2>Summary</h2>
      <p>{entry.summary}</p>
      <ul className="tags">
        {entry.tags.map((tag) => (
          <li key={tag}>{tag}</li>
        ))}
      </ul>
      <p className="meta">{formatTime(entry.created_at)}</p>
      <h2>Original text</h2>
      <div className="original">{entry.text}</div>
    </section>
  );
}
