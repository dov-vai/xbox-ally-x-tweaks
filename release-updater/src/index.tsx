import { addEventListener, definePlugin, removeEventListener, toaster } from "@decky/api";
import {
  ButtonItem,
  ConfirmModal,
  DialogButton,
  DialogControlsSectionHeader,
  DialogHeader,
  Field,
  Focusable,
  ModalRoot,
  Navigation,
  PanelSection,
  PanelSectionRow,
  TextField,
  ToggleField,
  showModal,
  staticClasses,
} from "@decky/ui";
import { type ReactNode, useEffect, useState } from "react";
import { FaCloudDownloadAlt, FaCog, FaDownload } from "react-icons/fa";

import * as api from "./api";
import type { Result, Source, State, Suggestion } from "./api";

const TITLE = "Release Updater";

function useUpdater() {
  const [state, setState] = useState<State>();
  useEffect(() => {
    const refresh = () => void api.getState().then(setState);
    refresh();
    addEventListener("changed", refresh);
    return () => removeEventListener("changed", refresh);
  }, []);
  return state;
}

/** Shows a failed result as a toast. Returns whether it went well. */
function report<T>(result: Result<T>): result is { ok: true; result: T } {
  if (!result.ok) toaster.toast({ title: TITLE, body: result.error });
  return result.ok;
}

async function install(source: Source, force = false) {
  const result = await api.update(source.id, force);
  if (!report(result)) return;
  const { confirm, install: request } = result.result;
  if (confirm) {
    showModal(
      <ConfirmModal
        strTitle={`Update ${source.name}?`}
        strDescription={confirm}
        strOKButtonText="Update"
        onOK={() => void install(source, true)}
      />,
    );
  } else if (request) {
    await api.requestInstall([request]);
  }
}

async function installAll() {
  const result = await api.updateAll();
  if (!report(result)) return;
  const { install: requests, confirm } = result.result;
  if (confirm.length) {
    toaster.toast({ title: TITLE, body: `Edited, so update separately: ${confirm.join(", ")}` });
  }
  if (requests.length) await api.requestInstall(requests);
}

function describe(source: Source) {
  if (source.error) return source.error;
  switch (source.status) {
    case "missing":
      return `Not installed. Latest is ${source.latest}`;
    case "available":
      return `${source.current ?? "Unknown version"} → ${source.latest}`;
    case "skipped":
      return `${source.current ?? "Previous version"}, skipping ${source.latest}`;
    default:
      return source.current;
  }
}

function SourceModal({ id, closeModal }: { id: string; closeModal?: () => void }) {
  const state = useUpdater();
  const [working, setWorking] = useState(false);
  const source = state?.sources.find((s) => s.id === id);
  if (!source) return <ModalRoot closeModal={closeModal} />;

  const run = async (action: () => Promise<unknown>, close = false) => {
    setWorking(true);
    await action();
    setWorking(false);
    if (close) closeModal?.();
  };
  const disabled = working || state?.busy;

  return (
    <ModalRoot closeModal={closeModal}>
      <DialogHeader>{source.name}</DialogHeader>
      <Field label={source.repo} description={describe(source)} />
      {source.silent && (
        <ToggleField
          label="Update automatically"
          checked={source.auto}
          disabled={disabled}
          onChange={(value) => void run(async () => report(await api.setOption(id, "auto", value)))}
        />
      )}
      <ToggleField
        label="Include pre-releases"
        checked={source.prerelease}
        disabled={disabled}
        onChange={(value) => void run(async () => report(await api.setOption(id, "prerelease", value)))}
      />
      <Focusable style={{ display: "flex", gap: "8px", marginTop: "16px" }} flow-children="horizontal">
        {source.status !== "current" && (
          <DialogButton disabled={disabled} onClick={() => void run(() => install(source), true)}>
            {source.status === "missing" ? "Install" : "Update"}
          </DialogButton>
        )}
        {source.backup && (
          <DialogButton
            disabled={disabled}
            onClick={() => void run(async () => report(await api.rollback(id)), true)}
          >
            Go back to {source.backup}
          </DialogButton>
        )}
        <DialogButton
          onClick={() => {
            closeModal?.();
            Navigation.NavigateToExternalWeb(source.url);
          }}
        >
          Release notes
        </DialogButton>
        <DialogButton disabled={disabled} onClick={() => void run(async () => report(await api.remove(id)), true)}>
          Stop following
        </DialogButton>
      </Focusable>
    </ModalRoot>
  );
}

function AddModal({ closeModal }: { closeModal?: () => void }) {
  const [repo, setRepo] = useState("");
  const [adding, setAdding] = useState("");
  const [suggestions, setSuggestions] = useState<Suggestion[]>();

  const loadSuggestions = () => void api.getSuggestions().then(setSuggestions);
  useEffect(loadSuggestions, []);

  const add = async (target: string) => {
    setAdding(target);
    const added = report(await api.add(target));
    setAdding("");
    if (added) {
      setRepo("");
      loadSuggestions();
      toaster.toast({ title: TITLE, body: `Now following ${target}` });
    }
  };

  return (
    <ModalRoot closeModal={closeModal}>
      <DialogHeader>Follow a GitHub repo</DialogHeader>
      <TextField
        label="Repo"
        description="A link or owner/name. It needs to publish releases with a CSS Loader theme or a Decky plugin."
        value={repo}
        disabled={!!adding}
        onChange={(e) => setRepo(e.target.value)}
      />
      <DialogButton
        style={{ marginTop: "8px" }}
        disabled={!repo.trim() || !!adding}
        onClick={() => void add(repo.trim())}
      >
        {adding ? "Checking the release…" : "Follow"}
      </DialogButton>
      {!!suggestions?.length && (
        <div style={{ marginTop: "16px" }}>
          <DialogControlsSectionHeader>Already installed</DialogControlsSectionHeader>
          {suggestions.map((s) => (
            <Field key={`${s.kind}:${s.name}`} label={s.name} description={s.repo}>
              <DialogButton disabled={!!adding} onClick={() => void add(s.repo)}>
                {adding === s.repo ? "Checking…" : "Follow"}
              </DialogButton>
            </Field>
          ))}
        </div>
      )}
    </ModalRoot>
  );
}

function IconButton(props: { label: string; disabled?: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <DialogButton
      aria-label={props.label}
      onOKActionDescription={props.label}
      disabled={props.disabled}
      onClick={props.onClick}
      style={{
        width: "36px",
        minWidth: 0,
        height: "36px",
        padding: 0,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      {props.children}
    </DialogButton>
  );
}

function SourceRow({ source, disabled }: { source: Source; disabled: boolean }) {
  const canUpdate = source.status === "available" || source.status === "missing";
  return (
    <Field
      label={source.name}
      description={describe(source)}
      childrenLayout="inline"
      inlineWrap="keep-inline"
      childrenContainerWidth="min"
      padding="compact"
    >
      <Focusable style={{ display: "flex", gap: "4px" }} flow-children="horizontal">
        {canUpdate && (
          <IconButton
            label={source.status === "missing" ? "Install" : "Update"}
            disabled={disabled}
            onClick={() => void install(source)}
          >
            <FaDownload />
          </IconButton>
        )}
        <IconButton
          label="Options"
          disabled={disabled}
          onClick={() => showModal(<SourceModal id={source.id} />)}
        >
          <FaCog />
        </IconButton>
      </Focusable>
    </Field>
  );
}

function Content() {
  const state = useUpdater();
  const [working, setWorking] = useState<"check" | "update">();
  if (!state) return null;

  const run = async (kind: "check" | "update", action: () => Promise<unknown>) => {
    setWorking(kind);
    await action();
    setWorking(undefined);
  };
  const disabled = !!working || state.busy;
  const updates = state.sources.filter((s) => s.status === "available").length;
  const checked = state.last_check
    ? `Last checked ${new Date(state.last_check * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}`
    : "Not checked yet";

  return (
    <PanelSection>
      {!!state.sources.length && (
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            description={checked}
            disabled={disabled}
            onClick={() =>
              void (updates ? run("update", installAll) : run("check", async () => report(await api.check())))
            }
          >
            {working === "check" && "Checking…"}
            {working === "update" && "Downloading…"}
            {!working && (updates ? `Update all (${updates})` : "Check for updates")}
          </ButtonItem>
        </PanelSectionRow>
      )}
      {state.sources.map((source) => (
        <PanelSectionRow key={source.id}>
          <SourceRow source={source} disabled={disabled} />
        </PanelSectionRow>
      ))}
      <PanelSectionRow>
        <ButtonItem layout="below" bottomSeparator="none" onClick={() => showModal(<AddModal />)}>
          Add a repo
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );
}

async function showNotices() {
  const notices = await api.takeNotices();
  if (notices.some((n) => n.reload_themes)) {
    await api.reloadThemes().catch((e) => console.error(`${TITLE}: couldn't reload themes`, e));
  }
  for (const { title, body } of notices) toaster.toast({ title, body });
}

export default definePlugin(() => {
  const notices = () => void showNotices();
  addEventListener("changed", notices);
  const stopListening = api.onInstallFinished(() => void api.reconcile());
  notices(); // from before the interface was ready

  return {
    name: TITLE,
    titleView: <div className={staticClasses.Title}>{TITLE}</div>,
    content: <Content />,
    icon: <FaCloudDownloadAlt />,
    onDismount() {
      removeEventListener("changed", notices);
      stopListening();
    },
  };
});
