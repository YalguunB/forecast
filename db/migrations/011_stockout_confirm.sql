-- «Нөөцгүй бололтой» өдрийг менежер батлах (DQ-12).
-- Нөөцийн файлгүй үед систем борлуулалтын хэв маягаас тооцоолсон тасалдал бүрийг DQ-12 асуудал болгон санал болгоно.
-- Менежер «accepted» (тийм, нөөц дууссан) эсвэл «rejected» (үгүй, эрэлт байгаагүй) гэж шийднэ.
-- rejected үед дахин байгуулахдаа (regrid) тэр өдрүүдийг тасалдал гэж тэмдэглэхгүй → эрэлтэд 0 болж орно.
-- Шийдээгүй тасалдлыг системийн тооцоогоор ашиглана.
ALTER TABLE curated.data_quality_issue DROP CONSTRAINT IF EXISTS data_quality_issue_rule_id_check;
ALTER TABLE curated.data_quality_issue
  ADD CONSTRAINT data_quality_issue_rule_id_check CHECK (rule_id ~ '^DQ-(0[1-9]|1[0-2])$');

ALTER TABLE curated.data_quality_issue DROP CONSTRAINT IF EXISTS data_quality_issue_action_check;
ALTER TABLE curated.data_quality_issue
  ADD CONSTRAINT data_quality_issue_action_check
  CHECK (action IN ('open','accepted','corrected','excluded','rejected'));
-- «rejected» нь зөвхөн тооцоолсон тасалдалд (DQ-12)
ALTER TABLE curated.data_quality_issue
  ADD CONSTRAINT data_quality_issue_rejected_dq12 CHECK (action <> 'rejected' OR rule_id = 'DQ-12');
