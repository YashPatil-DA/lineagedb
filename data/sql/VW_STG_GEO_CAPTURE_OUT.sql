--------------------------------------------------------
--  DDL for View VW_STG_GEO_CAPTURE_OUT
--------------------------------------------------------

  CREATE OR REPLACE FORCE EDITIONABLE VIEW "MZB_BCV_STG"."VW_STG_GEO_CAPTURE_OUT" ("FIRST_NAME", "LAST_NAME", "EMAIL_ADDRESS", "PHONE_NUMBER", "ZIP_CODE", "DSRT", "THD_ACCOUNT_NUMBER", "RADIUS") AS 
  select 
    first_name,
    last_name,
 email_address,
 phone_number,
 zip_code,
 dsrt,
 thd_account_number,
 radius
 from (
            SELECT distinct TRIM (
                       SUBSTR (
                           thd_party_account_name,
                           DECODE (INSTR (thd_party_account_name, '/'),
                                   0, 1,
                                   INSTR (thd_party_account_name, '/') + 1),
                           DECODE (INSTR (thd_party_account_name, '/'),
                                   0, INSTR (thd_party_account_name,
                                             ' ',
                                             1,
                                             2),
                                   LENGTH (thd_party_account_name))))
                       first_name,
                   TRIM (
                       SUBSTR (
                           thd_party_account_name,
                           DECODE (INSTR (thd_party_account_name, '/'),
                                   0,   INSTR (thd_party_account_name,
                                               ' ',
                                               1,
                                               2)
                                      + 1,
                                   1),
                           DECODE (INSTR (thd_party_account_name, '/'),
                                   0, LENGTH (thd_party_account_name),
                                   INSTR (thd_party_account_name, '/') - 1)))
                       last_name,
                   h.email_address,
                   h.phone_number,
                   NVL (h.zip_code, s.zip_cd_5) zip_code,
                   TO_CHAR (t.transaction_dt, 'YYYYMMDD') || LPAD (t.store_number, 4, 0 ) || LPAD (t.register_num, 5, 0) || LPAD (t.transaction_num, 5, 0)
                       dsrt,
                   thd_party_account_number thd_account_number,
--                 DECODE (H.ZIP_CODE, NULL, '015', '030') RADIUS
                   CASE WHEN (h.zip_code IS NOT NULL AND TRIM (
                       SUBSTR (
                           thd_party_account_name,
                           DECODE (INSTR (thd_party_account_name, '/'),
                                   0, 1,
                                   INSTR (thd_party_account_name, '/') + 1),
                           DECODE (INSTR (thd_party_account_name, '/'),
                                   0, INSTR (thd_party_account_name,
                                             ' ',
                                             1,
                                             2),
                                   LENGTH (thd_party_account_name)))) IS NOT NULL) THEN '000' ELSE '015' END radius
              FROM (SELECT ten.*
                      FROM mzb_bcv_stg.stg_pos3_tender ten) t,
                   mzb_bcv_stg.stg_pos4_basket h,
                   mzb_bcv_ods.tbmzb_tender_code tc,
                   mzb_bcv_ods.tbmzb_store s
             WHERE     t.register_num = h.register_num
                   AND t.transaction_dt = h.transaction_dt
                   AND t.store_number = h.store_number
                   AND t.transaction_num = h.transaction_num
                   AND s.store_num(+) = h.store_number
                   AND ( (h.zip_code IS NOT NULL OR s.mzb_store_id IS NOT NULL))
                   AND t.thd_party_account_name IS NOT NULL
                   AND t.tender_cd = tc.tender_cd
                 --  AND REGEXP_LIKE(REPLACE(REPLACE(THD_PARTY_ACCOUNT_NAME,'$',''),'/',''), '[^A-ZA-Z]')
                   AND REGEXP_INSTR (thd_party_account_name, '[[:digit:]]') = 0
                   AND NOT REGEXP_LIKE (
                               REPLACE (REPLACE (thd_party_account_name, '$', ''),
                                        '/',
                                        ''),
                               '^[[:digit:]]+$')
                   AND thd_party_account_name NOT IN ('OHIO VALLEY MALL/GC',
                                                      'RECIPIENT/GIFT CARD',
                                                      'YOU/A GIFT FOR',
                                                      'VISA CARDHOLDER/',
                                                      '/',
                                                      'VISA CARDHOLDER/',
                                                      'GIFT CARD RECIPIENT')
                   AND tc.mtch_typ_cd = 'TPARTY'
                   AND tc.tender_cd <> 'GIFT CARD'
                   AND NOT EXISTS
                           (SELECT 1
                              FROM mzb_bcv_ods.tbmzb_indiv_cust_xref x
                             WHERE     x.src_cust_num = thd_party_account_number
                                   AND x.src_match_typ_cd = 'TPARTY'))
        where first_name not like '%GIFT%'
        and last_name not like '%GIFT%'
        and last_name not like '%VISA%'
        and not regexp_like (last_name, '[0-9]')
        and not regexp_like (first_name, '[0-9]')
;
