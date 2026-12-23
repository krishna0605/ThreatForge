import { act, render, screen } from '@testing-library/react';
import { EditorView } from '@codemirror/view';
import RuleText from '@/components/work/RuleText';

const editor = () => EditorView.findFromDOM(screen.getByRole('textbox', { name: 'Rule text' }))!;
const text = () => editor().state.doc.toString();
const type = (letter: string) =>
  act(() => editor().dispatch({ changes: { from: editor().state.doc.length, insert: letter } }));

describe('rule text', () => {
  const onChange = jest.fn();
  const rule = (value: string) => <RuleText label="Rule text" value={value} onChange={onChange} />;

  it('keeps letters that are typed before the page has caught up', () => {
    const { rerender } = render(rule('a'));
    type('b');
    type('c');
    expect(onChange.mock.calls).toEqual([['ab'], ['abc']]);
    rerender(rule('ab'));
    expect(text()).toBe('abc');
    rerender(rule('abc'));
    expect(text()).toBe('abc');
  });

  it('takes over a text from outside, also one that was typed before', () => {
    const { rerender } = render(rule('a'));
    type('b');
    rerender(rule('ab'));
    type('c');
    rerender(rule('abc'));
    for (const value of ['ab', 'a', 'ab']) {
      rerender(rule(value));
      expect(text()).toBe(value);
    }
  });
});
