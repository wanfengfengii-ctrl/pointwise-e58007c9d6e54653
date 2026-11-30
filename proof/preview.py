from dataclasses import dataclass

from canvas.catalog import require_id
from canvas.database import write_transaction
from edits.admission import normalize_edit_request, plan_edit
from picture.composition import apply_coverage
from proof.baseline import load_proof_baseline
from proof.diff import changed_cells
from proof.drafts import Draft, save_draft


@dataclass(frozen=True)
class ProofResult:
    draft: Draft

    def to_payload(self):
        return {
            'canvas_id': self.draft.canvas_id,
            'draft_id': self.draft.draft_id,
            'base_revision_id': self.draft.base_revision_id,
            'pixels': self.draft.pixels,
            'changed_cells': self.draft.changes,
        }


def preview_draft(connection, canvas_id, draft_id, base_revision_id, edit):
    draft_id = require_id(draft_id, 'draft_id')
    request = normalize_edit_request(edit)
    with write_transaction(connection):
        baseline = load_proof_baseline(connection, canvas_id, base_revision_id)
        base = baseline.revision.pixels
        cells = plan_edit(baseline.canvas, base, request)
        candidate = apply_coverage(base, cells, request['color'])
        changes = changed_cells(baseline.canvas.layout, base, candidate)
        draft = Draft(canvas_id, draft_id, baseline.revision.revision_id,
                      request, candidate, changes)
        save_draft(connection, draft)
        return ProofResult(draft)
