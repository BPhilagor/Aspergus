import { Fragment } from 'react';
import { parseBlocks, type Block, type Inline } from '../lib/markdown';

/** Inline pieces as React elements. */
function InlineText({ pieces }: { pieces: Inline[] }) {
  return pieces.map((piece, index) => {
    switch (piece.kind) {
      case 'text':
        return <Fragment key={index}>{piece.text}</Fragment>;
      case 'code':
        return (
          <code key={index} className="rounded bg-slate-200 px-1 font-mono text-[0.9em]">
            {piece.text}
          </code>
        );
      case 'strong':
        return (
          <strong key={index} className="font-semibold">
            <InlineText pieces={piece.children} />
          </strong>
        );
      case 'em':
        return (
          <em key={index}>
            <InlineText pieces={piece.children} />
          </em>
        );
    }
  });
}

/** One block as a paragraph, heading or list. */
function BlockView({ block }: { block: Block }) {
  if (block.kind === 'heading') {
    return (
      <p className="font-semibold">
        <InlineText pieces={block.content} />
      </p>
    );
  }
  if (block.kind === 'list') {
    const List = block.ordered ? 'ol' : 'ul';
    return (
      <List
        className={`flex flex-col gap-0.5 pl-5 ${block.ordered ? 'list-decimal' : 'list-disc'}`}
      >
        {block.items.map((item, index) => (
          <li key={index}>
            <InlineText pieces={item} />
          </li>
        ))}
      </List>
    );
  }
  return (
    <p>
      {block.lines.map((line, index) => (
        <Fragment key={index}>
          {index > 0 && <br />}
          <InlineText pieces={line} />
        </Fragment>
      ))}
    </p>
  );
}

/**
 * Renders a model reply written in a small Markdown subset (bold, italic, code,
 * lists, headings), without ever injecting HTML.
 *
 * @param props.text - Reply text.
 */
export function RichText({ text }: { text: string }) {
  return (
    <div className="flex flex-col gap-2">
      {parseBlocks(text).map((block, index) => (
        <BlockView key={index} block={block} />
      ))}
    </div>
  );
}
