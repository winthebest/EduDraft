import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import Icon from "../components/Icon.jsx";

// Nhãn tiếng Việt cho vai trò trong tổ (dùng chung với GroupDetail).
export const GROUP_ROLES = {
  to_truong: { label: "Tổ trưởng", cls: "grp-role-lead" },
  gv_lau_nam: { label: "GV lâu năm", cls: "grp-role-senior" },
  gv_moi: { label: "GV mới", cls: "grp-role-new" },
};

const UsersGlyph = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M23 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" /></svg>
);

// Trang "Tổ chuyên môn": tổ mình tham gia + tạo tổ mới + tham gia bằng mã mời.
export default function Groups() {
  const navigate = useNavigate();
  const [groups, setGroups] = useState(null);
  const [error, setError] = useState("");
  const [joinCode, setJoinCode] = useState("");
  const [joining, setJoining] = useState(false);
  const [creating, setCreating] = useState(false); // mở modal tạo tổ
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api
      .listGroups()
      .then(setGroups)
      .catch((e) => setError(e.message));
  }, []);

  async function join(e) {
    e.preventDefault();
    if (!joinCode.trim() || joining) return;
    setJoining(true);
    setError("");
    try {
      const g = await api.joinGroup(joinCode.trim().toUpperCase());
      navigate(`/app/groups/${g.id}`);
    } catch (err) {
      setError(err.message || "Tham gia không thành công.");
    } finally {
      setJoining(false);
    }
  }

  async function create(e) {
    e.preventDefault();
    if (!name.trim() || saving) return;
    setSaving(true);
    setError("");
    try {
      const g = await api.createGroup({ name: name.trim(), description: description.trim() });
      navigate(`/app/groups/${g.id}`);
    } catch (err) {
      setError(err.message || "Tạo tổ không thành công.");
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="dash-hero">
        <div className="dash-welcome">
          <h1>Tổ chuyên môn</h1>
          <p>Chia sẻ giáo án trong tổ để xin góp ý, tổ trưởng duyệt bài tốt cho cả tổ dùng.</p>
        </div>
        <div className="dash-hero-actions">
          <button className="dash-create-btn" onClick={() => setCreating(true)}>
            <Icon name="plus" /> Tạo tổ mới
          </button>
        </div>
      </div>

      {error && (
        <p className="banner warn-banner" role="alert">
          {error}
        </p>
      )}

      <div className="grp-join-card">
        <div className="grp-join-info">
          <span className="grp-join-ic" aria-hidden="true"><UsersGlyph /></span>
          <div>
            <h3>Tham gia tổ bằng mã mời</h3>
            <p>Nhập mã do tổ trưởng cung cấp để vào tổ (vai trò GV mới).</p>
          </div>
        </div>
        <form className="grp-join" onSubmit={join}>
          <input
            value={joinCode}
            onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
            placeholder="VD: A1B2C3D4"
            maxLength={12}
            aria-label="Mã mời"
          />
          <button type="submit" className="btn btn-primary" disabled={!joinCode.trim() || joining}>
            {joining ? "Đang vào…" : "Tham gia"}
          </button>
        </form>
      </div>

      {groups === null && (
        <div className="proj-grid" aria-hidden="true">
          {[0, 1, 2].map((i) => (
            <div key={i} className="proj-card skeleton" style={{ minHeight: 150 }} />
          ))}
        </div>
      )}

      {groups !== null && groups.length === 0 && (
        <div className="dash-empty">
          <p>
            Bạn chưa ở trong tổ nào. Tạo tổ mới cho trường mình, hoặc nhập mã mời do tổ trưởng
            cung cấp.
          </p>
        </div>
      )}

      {groups !== null && groups.length > 0 && (
        <div className="proj-grid">
          {groups.map((g) => {
            const role = GROUP_ROLES[g.my_role] || GROUP_ROLES.gv_moi;
            return (
              <Link to={`/app/groups/${g.id}`} key={g.id} className="proj-card">
                <div className="proj-main">
                  <div className="proj-iconbox blue">
                    <UsersGlyph />
                  </div>
                  <div>
                    <h3 className="proj-title">{g.name}</h3>
                    <div className="proj-meta">{g.description || "Tổ chuyên môn Hóa học"}</div>
                  </div>
                </div>
                <span className={`grp-role grp-card-role ${role.cls}`}>{role.label}</span>
                <div className="proj-footer">
                  <span className="proj-clock">
                    <UsersGlyph /> {g.member_count} thành viên &nbsp;•&nbsp; {g.lesson_count} giáo án
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      )}

      {creating && (
        <div className="modal-backdrop" onClick={() => !saving && setCreating(false)}>
          <div className="modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
            <h3>
              <UsersGlyph /> Tạo tổ chuyên môn
            </h3>
            <p className="muted small">
              Bạn sẽ là <b>tổ trưởng</b>. Sau khi tạo, gửi mã mời cho đồng nghiệp để họ tham gia.
            </p>
            <form onSubmit={create}>
              <input
                className="modal-input"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Tên tổ (VD: Tổ Hóa — THPT Chu Văn An)"
                maxLength={255}
                autoFocus
              />
              <input
                className="modal-input"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Mô tả ngắn (không bắt buộc)"
                maxLength={2000}
              />
              <div className="modal-actions">
                <button type="button" className="btn btn-ghost" onClick={() => setCreating(false)} disabled={saving}>
                  Hủy
                </button>
                <button type="submit" className="btn btn-primary" disabled={name.trim().length < 2 || saving}>
                  {saving ? "Đang tạo…" : "Tạo tổ"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
