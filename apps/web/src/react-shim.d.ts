// Minimal React type declarations.
// The build sandbox has React 19 but not @types/react. Once dependencies can
// be installed, delete this file and add "@types/react" + "@types/react-dom";
// the code is written against the standard React API.
declare module 'react' {
  export interface ReactElement { type: unknown; props: unknown; key: string | null }
  export type ReactNode = ReactElement | string | number | boolean | null | undefined | Iterable<ReactNode>;
  export type Dispatch<A> = (value: A) => void;
  export type SetStateAction<S> = S | ((prev: S) => S);
  export function useState<S>(initial: S | (() => S)): [S, Dispatch<SetStateAction<S>>];
  export function useEffect(effect: () => void | (() => void), deps?: readonly unknown[]): void;
  export function useLayoutEffect(effect: () => void | (() => void), deps?: readonly unknown[]): void;
  export function useRef<T>(initial: T): { current: T };
  export function useMemo<T>(factory: () => T, deps: readonly unknown[]): T;
  export function useCallback<T>(fn: T, deps: readonly unknown[]): T;
  export function useId(): string;
  export interface Context<T> { Provider: (props: { value: T; children?: ReactNode }) => ReactElement | null }
  export function createContext<T>(defaultValue: T): Context<T>;
  export function useContext<T>(ctx: Context<T>): T;
  export function StrictMode(props: { children?: ReactNode }): ReactElement;
  export const Fragment: (props: { children?: ReactNode }) => ReactElement;
  export interface SyntheticEvent<T = Element> { preventDefault(): void; stopPropagation(): void; currentTarget: T; target: EventTarget }
  export type FormEvent<T = Element> = SyntheticEvent<T>;
  export interface ChangeEvent<T = Element> extends SyntheticEvent<T> { target: EventTarget & T }
  export interface KeyboardEvent<T = Element> extends SyntheticEvent<T> { key: string; shiftKey: boolean; nativeEvent: { isComposing: boolean } }
}

declare module 'react-dom/client' {
  import type { ReactNode } from 'react';
  export function createRoot(container: Element): { render(node: ReactNode): void; unmount(): void };
}

declare module 'react/jsx-runtime' {
  export const jsx: unknown;
  export const jsxs: unknown;
  export const Fragment: unknown;
}

declare namespace JSX {
  type Element = import('react').ReactElement;
  interface ElementAttributesProperty { props: object }
  interface ElementChildrenAttribute { children: object }
  interface IntrinsicAttributes { key?: string | number | null }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  interface IntrinsicElements { [tag: string]: any }
}
declare module '*.css';
