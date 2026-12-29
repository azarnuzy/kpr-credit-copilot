"""Data schemas for the application file and findings."""

from pydantic import AliasChoices, BaseModel, Field


class ApplicationForm(BaseModel):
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


class Finding(BaseModel):
    code: str = Field(description="Kode Temuan, misalnya SALARY_MISMATCH.")
    message: str = Field(description="Penjelasan singkat Temuan.")
    evidence: list[str] = Field(description="Bukti dari dokumen sumber.")
    document: str = Field(description="Nama dokumen sumber.")