function formatTime(iso) {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function EntryList({ entries, onSelect }) {
  if (!entries.length) {
    return <p className="empty">No saved entries yet.</p>;
  }

  return (
    <ul className="list">
      {entries.map((entry) => (
        <li key={entry.id} onClick={() => onSelect(entry.id)}>
          <div>{entry.summary}</div>
          <ul className="tags">
            {entry.tags.map((tag) => (
              <li key={tag}>{tag}</li>
            ))}
          </ul>
          <div className="meta">{formatTime(entry.created_at)}</div>
        </li>
      ))}
    </ul>
  );
}
