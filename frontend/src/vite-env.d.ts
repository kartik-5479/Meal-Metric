/// <reference types="vite/client" />

declare module '*.jsx' {
  import type { ComponentType } from 'react';
  const Component: ComponentType<Record<string, any>>;
  export default Component;
}
