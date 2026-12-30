/* Every drawer the first paint does not need. Loaded with the first figure. */
import type { Figure as Spec } from '../types';
import { Argument, Question, Steps, Table } from './Blocks';
import { Chart } from './Chart';
import { Html, Svg } from './Frames';
import { Geometry } from './Geometry';
import { NumberLine, Venn } from './Lines';
import { Mermaid } from './Mermaid';
import { Plot } from './Plot';

export function Draw({ spec, title, large = false }: { spec: Spec; title?: string; large?: boolean }) {
  switch (spec.kind) {
    case 'mermaid': return <Mermaid source={spec.source} large={large} />;
    case 'geometry': return <Geometry spec={spec} large={large} />;
    case 'plot': return <Plot spec={spec} large={large} />;
    case 'chart': return <Chart spec={spec} large={large} />;
    case 'table': return <Table spec={spec} />;
    case 'numberline': return <NumberLine spec={spec} large={large} />;
    case 'venn': return <Venn spec={spec} large={large} />;
    case 'argument': return <Argument spec={spec} />;
    case 'steps': return <Steps spec={spec} />;
    case 'question': return <Question spec={spec} />;
    case 'svg': return <Svg source={spec.source} {...(title ? { title } : {})} />;
    case 'html': return <Html source={spec.source} {...(title ? { title } : {})} {...(spec.height ? { height: spec.height } : {})} />;
    default: return null;
  }
}
