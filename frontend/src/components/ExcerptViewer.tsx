import { Fragment, useState } from "react";
import type { AnnotatedText, ExcerptDocument } from "../lib/api";
import { fmtDate, fmtNum, fmtSigned } from "../lib/format";

const CATEGORY_LABEL: Record<string, string> = {
  modal_uncertainty: "modal / uncertainty",
  risk_qualifiers: "risk qualifier",
  conditional_scope: "conditional scope",
  soft_outlook: "soft outlook",
};

function HighlightedText({ annotated }: { annotated: AnnotatedText }) {
  const { text, matches } = annotated;
  if (!matches.length) return <>{text}</>;

  const nodes: React.ReactNode[] = [];
  let cursor = 0;
  matches.forEach((m, i) => {
    if (m.start > cursor) nodes.push(<Fragment key={`t-${i}`}>{text.slice(cursor, m.start)}</Fragment>);
    nodes.push(
      <mark key={`m-${i}`} title={CATEGORY_LABEL[m.category] ?? m.category}>
        {text.slice(m.start, m.end)}
      </mark>,
    );
    cursor = m.end;
  });
  if (cursor < text.length) nodes.push(<Fragment key="t-last">{text.slice(cursor)}</Fragment>);
  return <>{nodes}</>;
}

function ExcerptCard({ doc }: { doc: ExcerptDocument }) {
  const [expanded, setExpanded] = useState(false);
  const isLive = doc.source_type === "edgar_live";
  const bodyText = expanded ? doc.annotated.text : doc.annotated.text.slice(0, 900);
  const truncated = !expanded && doc.annotated.text.length > 900;

  return (
    <article className="excerpt-doc">
      <div className="excerpt-doc-head">
        <div>
          <div className="excerpt-doc-title">{doc.document_title || doc.source_label}</div>
          <div className="excerpt-doc-meta">
            <span>{fmtDate(doc.filing_date)}</span>
            <span className="source-pill">{isLive ? "SEC EDGAR · live pipeline" : "Curated sample"}</span>
            {doc.source_url && (
              <a href={doc.source_url} target="_blank" rel="noreferrer">
                source ↗
              </a>
            )}
          </div>
        </div>
        <div className="excerpt-doc-stats">
          {doc.tone !== null && <span>tone {fmtSigned(doc.tone)}</span>}
          <span>hedge density {fmtNum(doc.annotated.hedge_density)}/100w</span>
          <span>{doc.annotated.hedge_count} phrase{doc.annotated.hedge_count === 1 ? "" : "s"} flagged</span>
        </div>
      </div>

      {doc.quotes.map((q, i) => (
        <blockquote className="excerpt-quote" key={i}>
          "{q.quote}"
          <cite>
            — {q.speaker}, {q.title}
          </cite>
        </blockquote>
      ))}

      {doc.annotated.text && (
        <>
          <div className="excerpt-body">
            <HighlightedText annotated={{ ...doc.annotated, text: bodyText }} />
            {truncated && "…"}
          </div>
          {doc.annotated.text.length > 900 && (
            <div className="excerpt-toggle">
              <button className="btn" onClick={() => setExpanded((v) => !v)}>
                {expanded ? "Show less" : "Read full excerpt"}
              </button>
            </div>
          )}
        </>
      )}
    </article>
  );
}

export function ExcerptViewer({ excerpts }: { excerpts: ExcerptDocument[] }) {
  if (!excerpts.length) {
    return <div className="empty-state">No excerpts available for this company yet.</div>;
  }
  return (
    <div className="excerpt-list">
      {excerpts.map((doc, i) => (
        <ExcerptCard doc={doc} key={i} />
      ))}
    </div>
  );
}
