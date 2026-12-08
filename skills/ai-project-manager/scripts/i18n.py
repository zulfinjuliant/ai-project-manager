"""Indonesian labels for report tables and status values. Text written by users is never translated."""

HEADS = {"Field": "Bidang", "Value": "Nilai", "Measure": "Ukuran", "Metric": "Metrik", "Kind": "Jenis", "Phase": "Fase",
         "Budget": "Anggaran", "Actual cost": "Biaya aktual", "Cost category": "Kategori biaya", "Milestone": "Tonggak",
         "Baseline": "Baseline", "Forecast / actual": "Prakiraan / aktual", "Slip (wd)": "Mundur (hari kerja)",
         "Activity": "Aktivitas", "Baseline finish": "Selesai baseline", "Forecast": "Prakiraan", "Float": "Float",
         "Start": "Mulai", "Finish": "Selesai", "Days": "Hari", "Risk": "Risiko", "Score": "Skor", "Rating": "Peringkat",
         "Owner": "Penanggung jawab", "Mitigation": "Mitigasi", "Status": "Status", "Issue": "Masalah",
         "Severity": "Keparahan", "Due": "Tenggat", "Plan": "Rencana", "Dependency": "Ketergantungan", "Type": "Tipe",
         "Required": "Dibutuhkan", "Impact": "Dampak", "Resource": "Sumber daya", "Role": "Peran",
         "Capacity %": "Kapasitas %", "Avg use %": "Rata-rata pakai %", "Peak %": "Puncak %", "Planned h": "Jam rencana",
         "Actual h": "Jam aktual", "Flags": "Tanda", "Deliverable": "Hasil", "Progress %": "Kemajuan %",
         "Acceptance criteria": "Kriteria penerimaan", "Criterion": "Kriteria",
         "Pass / Fail / Not tested": "Lulus / Gagal / Belum diuji", "Description": "Uraian", "Requestor": "Pemohon",
         "Schedule": "Jadwal", "Approved by": "Disetujui oleh", "Name": "Nama", "Interest": "Kepentingan",
         "Audience": "Audiens", "Purpose": "Tujuan", "Channel": "Saluran", "Frequency": "Frekuensi",
         "Escalation": "Eskalasi", "Check": "Pemeriksaan", "Result": "Hasil uji", "Sign-off": "Pengesahan",
         "Vendor": "Vendor", "Contract": "Kontrak", "Area": "Area", "What happened": "Kejadian",
         "Recommendation": "Rekomendasi", "Recorded by": "Dicatat oleh", "Accountable": "Akuntabel"}

# Applied only to the label column of Field / Measure tables.
LABELS = {"Project": "Proyek", "Reporting date": "Tanggal laporan", "Data as of": "Data per tanggal",
          "Project version": "Versi proyek", "Title": "Judul", "Project ID": "ID proyek", "Sponsor": "Sponsor",
          "Project manager": "Manajer proyek", "Methodology": "Metodologi", "Start / end": "Mulai / selesai",
          "Schedule variance (SV)": "Varians jadwal (SV)", "Cost variance (CV)": "Varians biaya (CV)",
          "Baseline": "Baseline"}

# Fixed status words produced by the scripts.
VALUES = {"Achieved": "Tercapai", "Delayed": "Terlambat", "Not yet due": "Belum jatuh tempo", "Critical": "Kritis",
          "High": "Tinggi", "Medium": "Sedang", "Low": "Rendah", "Open": "Terbuka", "None recorded.": "Belum ada catatan.",
          "TO BE CONFIRMED": "PERLU DIKONFIRMASI", "not available": "tidak tersedia", "NO OWNER": "TANPA PENANGGUNG JAWAB",
          "none": "belum ada", "no status date recorded": "belum ada tanggal status"}

COLUMNS_WITH_STATUS = ("Status", "Rating", "Severity")


def table(block):
    if not isinstance(block, dict):
        return VALUES.get(block, block) if isinstance(block, str) else block
    head = block["head"]
    rows = []
    for r in block["rows"]:
        row = [VALUES.get(v, v) if head[i] in COLUMNS_WITH_STATUS or v in ("not available", "TO BE CONFIRMED", "NO OWNER", "none", "no status date recorded") else v
               for i, v in enumerate(r)]
        if head[0] in ("Field", "Measure"):
            row[0] = LABELS.get(row[0], row[0])
        rows.append(row)
    return {"head": [HEADS.get(h, h) for h in head], "rows": rows}
