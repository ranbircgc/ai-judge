import {cleanup, render} from '@testing-library/react';
import {afterEach, expect, it} from 'vitest';
import AnswerText from './AnswerText';
afterEach(cleanup);
it('renders math after KaTeX dependency unification and suppresses remote model content',()=>{
 const value="A formula: $x^2+1$.\n\n![remote](https://example.invalid/image.png) [external](https://example.invalid/) <img src=\"https://example.invalid/unsafe.png\">\n\n$\\href{https://example.invalid/}{link}$";
 const {container}=render(<AnswerText value={value}/>);
 expect(container.querySelector('.katex')).not.toBeNull();
 expect(container.querySelector('img')).toBeNull();
 expect(container.querySelector('a')).toBeNull();
});
