/** Design contracts, not a working editor implementation.
 * Upstream GrapesJS ProjectData is validated by the pinned adapter, not by a cast.
 * Runtime validators and generated FastAPI types must replace handwritten copies.
 */
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
export type Id = string; // Server UUID4 hex, 32 lowercase hex characters.
export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
export type CssLength = `${number}px` | `${number}%` | 'auto';

export interface ComponentMeta {
  cpId: Id;
  label: string;
  locked: boolean;
  fidelity: 'editable' | 'restricted' | 'placeholder';
  scene: { depthOffset: number; thickness: number }; // View only, not CSS height.
}

export type ValueSource =
  | { kind: 'literal'; value: Json }
  | { kind: 'input'; field: string }; // No JS expressions or template eval.

export type Action =
  | { id: Id; kind: 'navigate'; pageId: Id }
  | { id: Id; kind: 'externalLink'; href: string; newTab: boolean }
  | {
      id: Id; kind: 'api'; targetId: Id; method: HttpMethod; path: string;
      query: Record<string, ValueSource>;
      body: Record<string, ValueSource>;
      trigger: 'click' | 'pageLoad'; // pageLoad is valid only for GET.
      output: Array<{ jsonPointer: string; componentId: Id; property: 'text' | 'imageSrc' }>;
    };

export interface EditorDocument {
  schemaVersion: 1;
  engine: { name: 'grapesjs'; version: string; project: Json };
  pages: Array<{ id: Id; enginePageId: string; name: string; route: string }>;
  componentMeta: Record<Id, ComponentMeta>;
  actions: Action[];
  events: Array<{ componentId: Id; event: 'click'; actionId: Id }>;
  assetIds: Id[];
  view: { activePageId: Id; viewport: { width: number; height: number }; layerGap: number };
}

export type EditorCommand =
  | { type: 'setStyle'; ids: Id[]; patch: Record<string, string> }
  | { type: 'setText'; id: Id; text: string }
  | { type: 'move'; id: Id; parentId: Id; index: number }
  | { type: 'setScene'; id: Id; patch: Partial<ComponentMeta['scene']> }
  | { type: 'remove'; ids: Id[] };

export interface Geometry {
  componentId: Id; parentId: Id | null;
  x: number; y: number; width: number; height: number; depth: number;
  visible: boolean; coordinateSpace: 'document-css-px';
}

export interface EditorAdapter {
  load(document: EditorDocument): Promise<void>;
  serialize(): EditorDocument;
  transact(label: string, commands: EditorCommand[]): void;
  select(ids: Id[]): void;
  measure(pageId: Id): Promise<Geometry[]>;
  subscribe(listener: (event: 'document' | 'selection' | 'geometry') => void): () => void;
  undo(): void;
  redo(): void;
  dispose(): void;
}

export interface SaveEnvelope { document: EditorDocument; }
export interface DocumentResponse extends SaveEnvelope { revision: number; updatedAt: string; }
export interface ApiError { detail: string; errorCode: string; requestId: string; }
export interface UrlImportRequest {
  targetId: Id; path: string; viewport: { width: number; height: number }; baseRevision: number;
}

export type PreviewMessage =
  | { type: 'navigate'; pageId: Id }
  | { type: 'executeAction'; actionId: Id; input: Record<string, Json> };
// Only accept messages on the current authenticated MessageChannel.
// Numeric values must be finite; references and max nesting are server-validated.
// External link protocols and output properties are independently allow-listed.
