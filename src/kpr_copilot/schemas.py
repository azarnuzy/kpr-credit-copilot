"""Data schemas for the application file and findings."""

from typing import Literal

from pydantic import AliasChoices, BaseModel, Field


class Document(BaseModel):
    """Base schema for one extracted document."""

    readable: bool | None = Field(
        default=None,
        exclude=True,
        description="false jika ada angka wajib yang tidak bisa dibaca dengan pasti. Selain itu true.",
    )


class ApplicationForm(Document):
    """Formulir pengajuan. Accepts English field names or the Indonesian keys in data/berkas."""

    name: str = Field(validation_alias=AliasChoices("name", "nama"), description="Nama Pemohon.")
    loan_amount: int = Field(
        validation_alias=AliasChoices("loan_amount", "jumlah_pinjaman"),
        description="Jumlah pinjaman dalam rupiah.",
    )
    tenor_months: int = Field(
        validation_alias=AliasChoices("tenor_months", "tenor_bulan"),
        description="Tenor pinjaman dalam bulan.",
    )
    house_price: int = Field(
        validation_alias=AliasChoices("house_price", "harga_rumah"),
        description="Harga rumah dalam rupiah.",
    )
    annual_rate: float = Field(
        validation_alias=AliasChoices("annual_rate", "bunga_tahunan"),
        description="Bunga tahunan, contoh 0.085 untuk 8,5 persen.",
    )
    stated_net_salary: int = Field(
        validation_alias=AliasChoices("stated_net_salary", "gaji_bersih_dinyatakan"),
        description="Gaji bersih yang dinyatakan Pemohon dalam rupiah.",
    )
    stated_other_installments: int = Field(
        validation_alias=AliasChoices("stated_other_installments", "cicilan_lain_dinyatakan"),
        description="Cicilan lain yang dinyatakan Pemohon per bulan dalam rupiah.",
    )


class Payslip(Document):
    name: str = Field(description="Nama karyawan di slip gaji.")
    company: str = Field(description="Nama perusahaan pemberi kerja.")
    net_salary: int = Field(description="Gaji bersih bulanan dalam rupiah.")


class Transaction(BaseModel):
    date: str = Field(description="Tanggal transaksi dengan format YYYY-MM-DD.")
    description: str = Field(description="Keterangan transaksi.")
    type: Literal["debit", "credit"] = Field(description="debit untuk uang keluar, credit untuk uang masuk.")
    amount: int = Field(description="Nominal transaksi dalam rupiah.")


class BankStatement(Document):
    opening_balance: int | None = Field(
        default=None,
        exclude=True,
        description="Saldo awal yang tertulis di dokumen. null jika tidak tertulis.",
    )
    closing_balance: int | None = Field(
        default=None,
        exclude=True,
        description="Saldo akhir yang tertulis di dokumen. null jika tidak tertulis.",
    )
    transactions: list[Transaction] = Field(description="Semua transaksi di mutasi rekening, dari semua halaman.")


class Facility(BaseModel):
    lender: str = Field(description="Nama pemberi pinjaman.")
    monthly_installment: int = Field(description="Cicilan bulanan dalam rupiah.")
    outstanding: int = Field(description="Sisa pinjaman dalam rupiah.")
    collectibility: int = Field(ge=1, le=5, description="Kelas kelancaran bayar dari 1 sampai 5.")
    status: Literal["active", "closed"] = Field(description="Status fasilitas: active untuk aktif, closed untuk lunas.")


class CreditHistory(Document):
    facilities: list[Facility] = Field(description="Semua fasilitas kredit Pemohon.")


class Appraisal(Document):
    market_value: int = Field(description="Nilai pasar rumah menurut Laporan Appraisal dalam rupiah.")


class Finding(BaseModel):
    code: str = Field(description="Kode Temuan, misalnya SALARY_MISMATCH.")
    message: str = Field(description="Penjelasan singkat Temuan.")
    evidence: list[str] = Field(description="Bukti dari dokumen sumber.")
    document: str = Field(description="Nama dokumen sumber.")