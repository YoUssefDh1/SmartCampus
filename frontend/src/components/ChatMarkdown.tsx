import { Fragment, type ReactNode } from "react";

// Rendu sûr du sous-ensemble de Markdown que produit l'assistant : paragraphes, listes,
// gras, liens et renvois aux sources « [1] ». Aucun HTML brut n'est interprété :
// tout passe par des éléments React, le texte reste échappé.

// Ordre : gras, lien [texte](url), lien entre chevrons <https://…>, adresse nue, renvoi [n].
const INLINE = /\*\*([^*]+)\*\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|<(https?:\/\/[^\s<>]+)>|(https?:\/\/[^\s<>()]+[^\s<>().,;:!?'"])|\[(\d{1,2})\]/g;

function inline(text: string, keyPrefix: string, sourceCount: number): ReactNode[] {
  const nodes: ReactNode[] = [];
  let last = 0;
  let index = 0;
  for (const match of text.matchAll(INLINE)) {
    const start = match.index ?? 0;
    if (start > last) nodes.push(text.slice(last, start));
    const key = `${keyPrefix}-${index++}`;
    const [, bold, label, href, angled, plain, citation] = match;
    const bare = angled ?? plain;
    if (bold) nodes.push(<strong key={key}>{bold}</strong>);
    // « [<https://…>](https://…) » : les chevrons ne font pas partie du texte du lien.
    else if (href) nodes.push(<a key={key} href={href} target="_blank" rel="noopener noreferrer">{label.replace(/^<(.+)>$/, "$1")}</a>);
    else if (bare) nodes.push(<a key={key} href={bare} target="_blank" rel="noopener noreferrer">{bare}</a>);
    else if (citation) {
      const n = Number(citation);
      nodes.push(n >= 1 && n <= sourceCount
        ? <sup key={key} className="cite" title={`Source ${n}`}>{n}</sup>
        : `[${citation}]`);
    }
    last = start + match[0].length;
  }
  if (last < text.length) nodes.push(text.slice(last));
  return nodes;
}

type Block = { kind: "p"; lines: string[] } | { kind: "ul" | "ol"; items: string[] };

const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUMBERED = /^\s*\d{1,2}[.)]\s+(.*)$/;

function blocks(text: string): Block[] {
  const result: Block[] = [];
  for (const raw of text.replace(/\r\n/g, "\n").split("\n")) {
    const line = raw.replace(/^#{1,6}\s+/, "").trimEnd();
    const bullet = BULLET.exec(line);
    const numbered = bullet ? null : NUMBERED.exec(line);
    const current = result[result.length - 1];
    if (bullet || numbered) {
      const kind = bullet ? "ul" : "ol";
      const item = (bullet ?? numbered)![1];
      if (current && current.kind === kind) current.items.push(item);
      else result.push({ kind, items: [item] });
    } else if (!line.trim()) {
      result.push({ kind: "p", lines: [] });
    } else if (current && current.kind === "p") {
      current.lines.push(line);
    } else {
      result.push({ kind: "p", lines: [line] });
    }
  }
  return result.filter((block) => block.kind !== "p" || block.lines.length > 0);
}

export default function ChatMarkdown({ text, sourceCount = 0 }: { text: string; sourceCount?: number }) {
  return (
    <div className="md" dir="auto">
      {blocks(text).map((block, b) => {
        if (block.kind === "p") {
          return (
            <p key={b}>
              {block.lines.map((line, l) => (
                <Fragment key={l}>{l > 0 && <br />}{inline(line, `${b}-${l}`, sourceCount)}</Fragment>
              ))}
            </p>
          );
        }
        const List = block.kind;
        return (
          <List key={b}>
            {block.items.map((item, i) => <li key={i}>{inline(item, `${b}-${i}`, sourceCount)}</li>)}
          </List>
        );
      })}
    </div>
  );
}
