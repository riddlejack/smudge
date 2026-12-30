import { createContext, useContext, type ReactNode } from 'react';
import type { Part } from './types';

export type ToolPart = Extract<Part, { type: 'tool' }>;
export type ThinkPart = Extract<Part, { type: 'think' }>;
export type AskPart = Extract<Part, { type: 'ask' }>;

/** What a host draws itself. Everything is optional. */
export interface Renderers {
  /** By figure kind: 'question', 'x-map'. Wins over the kit's own. */
  figures?: Record<string, (p: { spec: any; title?: string }) => ReactNode>;
  /** Return undefined to keep the kit's link. */
  link?: (href: string, children: ReactNode) => ReactNode | undefined;
  /** The opened body of a tool row. */
  tool?: (part: ToolPart) => ReactNode | undefined;
  /** One line under the built-in question card: "Practice only, not in your record." */
  questionNote?: string;
  /** The built-in question card was answered. */
  onQuestion?: (questionId: string | undefined, choice: string | string[]) => void;
}

const none: Renderers = {};
export const RendererContext = createContext<Renderers>(none);
export const useRenderers = () => useContext(RendererContext);
