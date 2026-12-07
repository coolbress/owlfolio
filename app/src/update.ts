// A new version is offered and never taken under what is being typed: this
// window reloads only when the person accepts here (#160).
export type Register = (options: {
  onNeedRefresh: () => void;
  onNeedReload: () => void;
}) => () => Promise<void>;

export function watchForUpdate(
  register: Register,
  offer: (accept: () => void) => void,
  reload: () => void,
): void {
  let accepted = false;
  let takenElsewhere = false;
  const take = register({
    onNeedRefresh: () =>
      offer(() => {
        accepted = true;
        if (takenElsewhere) reload();
        else void take();
      }),
    // The plugin's own default reloads every open window, this one too.
    onNeedReload: () => {
      if (accepted) reload();
      else takenElsewhere = true;
    },
  });
}
