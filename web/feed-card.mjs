// Optional enhancement for a chart already rendered on /feed/. Resolve archived
// readings from this repository, even when the document is on another route.
import { profileView } from "./profiles.mjs";
import { evidence } from "./trace.mjs";
import { companionView } from "./companion-views.mjs";
import { destinations } from "./tools.mjs";
import { link } from "./shared.mjs";

export function attach({ card, data, before, after, beside = after, select }) {
  const proof = evidence(card, data);
  const profile = profileView(card, data, select);
  if (profile) beside.append(profile.panel);
  const supplier = (t) =>
    destinations(card.k, card.id, data.other || "", t).find((x) => x.supplies);
  const tool = supplier(data.focus);
  const view =
    tool && companionView(card, data, select, tool, proof.editionFor);
  if (view) (view.below ? after : before).append(view.panel);
  const open = tool && link("Open in " + tool.title + " →", tool.path);
  if (open) after.append(open);
  if (data.explore)
    for (const { title, path } of destinations(card.k, card.id))
      after.append(link(title + " →", path));
  after.append(proof.panel);
  return (i) => {
    proof.update(i);
    profile?.update(i);
    view?.update?.(i);
    if (open) open.href = supplier(data.points[i][0]).path;
  };
}
