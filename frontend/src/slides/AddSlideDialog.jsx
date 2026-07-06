import { createPortal } from "react-dom";
import { TEMPLATES, GROUP_LABEL, TIER_SHORT } from "./registry.js";

// Picker "Thêm slide": liệt kê 17 template gom theo 3 nhóm, mỗi mẫu gắn badge nhóm + mức AI +
// bắt buộc/tuỳ chọn. Chọn -> onPick(key) chèn slide sau slide hiện tại.
const GROUPS = ["fixed", "activity", "material"];

export default function AddSlideDialog({ onPick, onClose }) {
  const byGroup = { fixed: [], activity: [], material: [] };
  Object.keys(TEMPLATES).forEach((k) => byGroup[TEMPLATES[k].group].push(k));

  return createPortal(
    <div className="ss-backdrop" onClick={onClose}>
      <div className="ss-modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <h3>＋ Thêm slide</h3>
        <p className="ss-muted ss-small">
          Chọn một mẫu để chèn sau slide hiện tại. Mẫu <b>AI</b> sẽ tự điền được từ giáo án; mẫu{" "}
          <b>GV</b> chèn khung rỗng để bạn tự làm.
        </p>
        {GROUPS.map((g) => (
          <div className="ss-grp" key={g}>
            <div className="ss-grp-h">
              <i className={"ss-dot ss-g-" + g} /> {GROUP_LABEL[g]}
            </div>
            <div className="ss-tpl-grid">
              {byGroup[g].map((k) => {
                const t = TEMPLATES[k];
                return (
                  <button key={k} className="ss-tpl" onClick={() => onPick(k)}>
                    <div className="ss-tpl-name">
                      <span>{t.name}</span>
                      <span className={"ss-tier ss-tier-" + t.tier}>{TIER_SHORT[t.tier]}</span>
                    </div>
                    <div className="ss-tpl-hint">{t.hint}</div>
                    {t.req ? <div className="ss-req">• bắt buộc</div> : <div className="ss-small ss-muted">tùy chọn</div>}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
        <div className="ss-modal-actions">
          <button className="ss-btn" onClick={onClose}>Đóng</button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
