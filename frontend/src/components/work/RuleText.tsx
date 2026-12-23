'use client';

import { useEffect, useEffectEvent, useImperativeHandle, useRef } from 'react';
import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands';
import { bracketMatching, HighlightStyle, indentOnInput, StreamLanguage, syntaxHighlighting } from '@codemirror/language';
import { lintGutter, setDiagnostics } from '@codemirror/lint';
import { EditorState } from '@codemirror/state';
import { drawSelection, EditorView, highlightActiveLine, highlightActiveLineGutter, keymap, lineNumbers } from '@codemirror/view';
import { tags } from '@lezer/highlight';
import type { Remark } from '@/lib/rules';

const WORDS = new Set(
  ('rule private global import include meta strings condition and or not any all none of them for in at true false ' +
    'filesize entrypoint contains icontains startswith endswith matches defined nocase wide ascii fullword xor base64').split(' '),
);

interface State {
  inside: '' | 'comment' | 'bytes';
}

const yara = StreamLanguage.define<State>({
  name: 'yara',
  startState: () => ({ inside: '' }),
  token(stream, state) {
    if (state.inside === 'comment') {
      if (stream.skipTo('*/')) {
        stream.match('*/');
        state.inside = '';
      } else stream.skipToEnd();
      return 'comment';
    }
    if (state.inside === 'bytes') {
      if (stream.next() === '}') state.inside = '';
      return 'string';
    }
    if (stream.eatSpace()) return null;
    if (stream.match('//')) {
      stream.skipToEnd();
      return 'comment';
    }
    if (stream.match('/*')) {
      state.inside = 'comment';
      return 'comment';
    }
    if (stream.match(/^\{(?=\s*[\da-f?]{2}\b)/i)) {
      state.inside = 'bytes';
      return 'string';
    }
    if (stream.match(/^"(?:[^"\\]|\\.)*"?/) || stream.match(/^\/(?:[^/\\]|\\.)+\/[is]*/)) return 'string';
    if (stream.match(/^[$#@!]\w*\*?/)) return 'variableName';
    if (stream.match(/^(?:0x[\da-f]+|\d+(?:KB|MB)?)\b/i)) return 'number';
    const word = stream.match(/^[a-z_]\w*/i) as RegExpMatchArray | null;
    if (word) return WORDS.has(word[0]) ? 'keyword' : null;
    stream.next();
    return null;
  },
  languageData: { commentTokens: { line: '//', block: { open: '/*', close: '*/' } } },
});

const colors = HighlightStyle.define([
  { tag: tags.comment, color: 'var(--mute)' },
  { tag: tags.string, color: 'var(--good)' },
  { tag: tags.keyword, color: 'var(--accent)' },
  { tag: tags.variableName, color: 'var(--caution)' },
  { tag: tags.number, color: 'var(--danger)' },
]);

const look = EditorView.theme({
  '&': { fontSize: '0.875rem', color: 'var(--ink)', backgroundColor: 'transparent' },
  '&.cm-focused': { outline: 'none' },
  '.cm-scroller': { fontFamily: 'var(--font-mono)', lineHeight: '1.625rem', minHeight: '26rem' },
  '.cm-content': { padding: '12px 0', caretColor: 'var(--ink)' },
  '.cm-line': { padding: '0 16px 0 8px' },
  '.cm-gutters': { paddingLeft: '8px', backgroundColor: 'transparent', color: 'var(--mute)', border: 'none' },
  '.cm-activeLine, .cm-activeLineGutter': { backgroundColor: 'var(--soft)' },
  '.cm-activeLineGutter': { color: 'var(--ink)' },
  '.cm-cursor': { borderLeftColor: 'var(--ink)' },
  '&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground, .cm-selectionBackground': {
    backgroundColor: 'color-mix(in srgb, var(--accent) 24%, transparent)',
  },
  '.cm-matchingBracket, &.cm-focused .cm-matchingBracket': { backgroundColor: 'var(--tint)', outline: '1px solid var(--line)' },
  '.cm-tooltip': { backgroundColor: 'var(--surface)', border: '1px solid var(--line)', borderRadius: '10px', overflow: 'hidden' },
  '.cm-diagnostic': { padding: '8px 12px', fontFamily: 'var(--font-sans)' },
});

export interface RuleTextHandle {
  goTo: (line: number) => void;
}

interface Props {
  label: string;
  value: string;
  onChange?: (text: string) => void;
  /** Mistakes and warnings to mark in the text. */
  remarks?: (Remark & { bad: boolean })[];
  handle?: React.Ref<RuleTextHandle>;
}

/** The text of a rule, with line numbers, colors and marked mistakes. Without `onChange` it is read-only. */
export default function RuleText({ label, value, onChange, remarks, handle }: Props) {
  const boxRef = useRef<HTMLDivElement>(null);
  const viewRef = useRef<EditorView>(null);
  /** Texts that were passed on to `onChange` and may still come back as `value`. */
  const passedOn = useRef(new Set<string>());
  const changed = useEffectEvent((text: string) => {
    passedOn.current.add(text);
    onChange?.(text);
  });
  const start = useEffectEvent(() => ({ text: value, fixed: !onChange, label }));

  useEffect(() => {
    const { text, fixed, label: name } = start();
    const view = new EditorView({
      parent: boxRef.current!,
      state: EditorState.create({
        doc: text,
        extensions: [
          lineNumbers(),
          yara,
          syntaxHighlighting(colors),
          look,
          EditorView.contentAttributes.of({
            'aria-label': name,
            ...(!fixed && { 'aria-description': 'Tab indents. Press Escape and then Tab to leave the text.' }),
          }),
          fixed
            ? [EditorState.readOnly.of(true)]
            : [
                history(),
                drawSelection(),
                bracketMatching(),
                indentOnInput(),
                highlightActiveLine(),
                highlightActiveLineGutter(),
                lintGutter(),
                keymap.of([...defaultKeymap, ...historyKeymap, indentWithTab]),
              ],
          EditorView.updateListener.of((update) => update.docChanged && changed(update.state.doc.toString())),
        ],
      }),
    });
    viewRef.current = view;
    return () => view.destroy();
  }, []);

  // The text can also change from outside, for example when a draft is discarded.
  // While someone types fast, `value` is still an earlier text. Putting that back would lose letters.
  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    if (view.state.doc.toString() !== value) {
      if (passedOn.current.has(value)) return;
      view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: value } });
    }
    passedOn.current.clear();
  }, [value]);

  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    const { doc } = view.state;
    view.dispatch(
      setDiagnostics(
        view.state,
        (remarks ?? [])
          .filter(({ line }) => line)
          .map(({ line, message, bad }) => {
            const { from, to } = doc.line(Math.min(line!, doc.lines));
            return { from, to, message, severity: bad ? ('error' as const) : ('warning' as const) };
          }),
      ),
    );
  }, [remarks]);

  useImperativeHandle(handle, () => ({
    goTo(line) {
      const view = viewRef.current;
      if (!view) return;
      const { from } = view.state.doc.line(Math.min(line, view.state.doc.lines));
      view.dispatch({ selection: { anchor: from }, effects: EditorView.scrollIntoView(from, { y: 'center' }) });
      view.focus();
    },
  }));

  return <div ref={boxRef} className="min-h-[26rem] overflow-hidden" />;
}
