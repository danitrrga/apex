// What the rest of Apex may ask of a program that runs agents, and nothing more. No word of that program leaves this folder.

/**
 * `refused`: it did not happen. `unsure`: it may have happened, so look before doing it again. `down`: no answer for as long as
 * one is waited for, so it may have happened too. `sender`: the thread's sender no longer coordinates its run; `open` it again.
 */
export class HostError extends Error {
  kind: 'refused' | 'unsure' | 'down' | 'sender';
  constructor(kind: HostError['kind'], message: string) {
    super(message);
    this.kind = kind;
  }
}

/** The field `host` of a thread's file, which only this folder reads. The names are the ones `state.json` has today. */
export interface Session {
  orca_run: string;
  terminal: string;
}

export interface NewWorkspace {
  repo: string;
  name: string;
  base: string;
  branch?: string;
  /** the path of the workspace it is a child of */
  parent?: string;
  comment: string;
}

export interface Workspace {
  id: string;
  path: string;
  branch: string;
  head: string;
}

export interface Start {
  /** a UUID that the caller saved: the same one for every time this start is asked */
  request: string;
  /** the file with the agent's text */
  brief: string;
  workspace: string;
  agent: string;
  model: string;
  title: string;
}

export type End = 'succeeded' | 'failed' | 'stopped';

export interface Look {
  end?: End;
  /** its session is over, whether or not it said how it went */
  exited: boolean;
  idle: boolean;
  /** waits on a person, unless the host proves it does not */
  waiting: boolean;
  /** the host's own words for when it last did something: `just now`, `20m ago` */
  lastActivity?: string;
}

export interface Reply {
  word: string;
  path: string;
  commits?: number;
  /** the whole line: a judging step reads the other counts too */
  line: string;
  /** of the message that holds it */
  id: string;
}

export interface Transcript {
  /** the reply lines that the agent wrote, in order: a host may keep only the last messages of a chat */
  replies: Reply[];
  /** the last text of the agent */
  text?: string;
  /** what it was told and what its tools answered: the lines that are not its own */
  heard: { id: string; text: string }[];
}

export interface Agent {
  id: string;
  workspace: string;
  /** its own terminal */
  terminal: string;
  end?: End;
}

export interface Question {
  id: string;
  agent: string;
  text: string;
  since: string;
  answered: boolean;
  /** false: a notice of the host (a usage limit, a permission), which takes no reply */
  asks: boolean;
  /** the permission that `deny` refuses */
  prompt?: string;
  /** when a usage limit ends */
  until?: string;
}

export interface Host {
  /** What is missing to run agents here, or nothing. Answers at once. */
  missing(): Promise<string | undefined>;
  /** How an agent finishes, and the way of asking it leaves alone. */
  words: { finish: string; ask: string };

  workspaceCreate(wanted: NewWorkspace): Promise<Workspace>;
  /** The id of the workspace at `path`, left with no terminal: for one whose creation was not answered. */
  workspaceAt(path: string): Promise<string | undefined>;
  /** Never by force: a workspace with work in it stays. */
  workspaceRemove(id: string): Promise<{ branchDeleted: boolean }>;
  terminals(path: string): Promise<{ id: string; title: string }[]>;
  /** Hides the project at `path` from what the person sees, and says whether there is one. */
  hideProject(path: string): Promise<boolean>;

  /** The sender and the run of one thread: made, or taken up again with the same run. */
  open(session: Session | undefined, objective: string): Promise<Session>;
  /** Closes the sender when no agent of its run is live, and says whether it did. */
  close(session: Session): Promise<boolean>;

  start(session: Session, start: Start): Promise<string>;
  look(agent: string): Promise<Look>;
  read(agent: string): Promise<Transcript>;
  /** A message to an agent that has ended its turn. It gets a new id, and `chat` says where the message landed. */
  followUp(
    session: Session,
    agent: string,
    message: { subject: string; file: string; request: string },
  ): Promise<{ agent: string; chat: 'there' | 'reopened' | 'new' }>;
  /** Newest first. */
  agents(session: Session): Promise<Agent[]>;
  /** All questions of the run, answered or not; `undefined` when there are too many to know. */
  questions(session: Session): Promise<Question[] | undefined>;
  answer(session: Session, question: string, file: string, request: string): Promise<void>;
  deny(session: Session, agent: string, prompt: string, reason: string): Promise<void>;
  /** `once`: a run that is ending does not wait for the host. */
  stop(agent: string, options?: { once?: boolean }): Promise<void>;
  release(agent: string, options?: { once?: boolean }): Promise<void>;
  /** How much of the limits is used, as shares of 1. 07.5 fills this in. */
  limits(): Promise<{ fiveHours: number; week: number } | undefined>;
}
