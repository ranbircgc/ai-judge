import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
// Model output is untrusted: suppress remote images and links and do not render raw HTML.
export default function AnswerText({value,verdict=false}:{value:string;verdict?:boolean}){
 const prepared=value.replace(/\t(?=imes\b)/g,'\\t').replace(/\\\(([\s\S]*?)\\\)/g,(_,m)=>'$'+m+'$').replace(/\\\[([\s\S]*?)\\\]/g,(_,m)=>'\n$$\n'+m+'\n$$\n');
 return <div className={'answer formatted '+(verdict?'verdict-answer':'')}><Markdown skipHtml remarkPlugins={[remarkGfm,remarkMath]} rehypePlugins={[[rehypeKatex,{trust:false,strict:'warn',maxExpand:500,maxSize:20}]]} components={{img:({alt})=><span>{alt||'Image omitted'}</span>,a:({children})=><span>{children}</span>}}>{prepared}</Markdown></div>
}
