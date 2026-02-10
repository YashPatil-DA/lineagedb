--------------------------------------------------------
--  DDL for Package Body PKG_BCV_LOAD_DWH_DIM
--------------------------------------------------------

  CREATE OR REPLACE EDITIONABLE PACKAGE BODY "MZB_BCV_LOAD"."PKG_BCV_LOAD_DWH_DIM" AS

   /******************************************************************************
   NAME:       PKG_BCV_LOAD_DWH_DIM
   PURPOSE:
   REVISIONS:
   VER        DATE          AUTHOR        DESCRIPTION
   ---------  ----------    ------------  ------------------------------------
   1.0        30-JAN-2018   GANGAN        PACKAGE TO LOAD INDIVIDUAL DIM TABLES IN THE MART 
   ******************************************************************************/

  PROCEDURE PRC_PROCESS_STATUS (P_STEP_NAME IN VARCHAR2, P_STATUS IN VARCHAR2) AS
  -- UPDATE MZB_BCV_STG.STG_PRCS_STATUS AFTER EVERY STEP R - RUNNING, E - ERROR, C - COMPLETED

  BEGIN
      UPDATE MZB_BCV_STG.STG_PRCS_STATUS
         SET PROCESS_STATUS = P_STATUS, PROCESS_RUN_DTM = SYSDATE
       WHERE PROCESS_NAME = 'LOAD_DWH_DIM'
         AND STEP_NAME = P_STEP_NAME;

      COMMIT;
  END PRC_PROCESS_STATUS;

  PROCEDURE MAIN (p_execid NUMBER) AS
  BEGIN

    gv_checkpoint := 'PKG_BCV_LOAD_DWH_DIM';
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Mart dataload - Started');

    FOR R_EXEC_STEP  IN (SELECT  STEP_NAME, STEP_PROCEDURE, PROCESS_ORDER, PROCESS_STATUS
                          FROM  MZB_BCV_STG.STG_PRCS_STATUS
                          WHERE PROCESS_ORDER >= NVL((SELECT  PROCESS_ORDER
                                                        FROM  MZB_BCV_STG.STG_PRCS_STATUS
                                                        WHERE PROCESS_STATUS = 'E'
                                                          AND PROCESS_NAME = 'LOAD_DWH_DIM'),1)
                            AND PROCESS_NAME = 'LOAD_DWH_DIM'
      ORDER BY PROCESS_ORDER)
    LOOP

      EXECUTE IMMEDIATE 'BEGIN PKG_BCV_LOAD_DWH_DIM.' || R_EXEC_STEP.STEP_PROCEDURE || '(' ||p_execid || '); END;'; 

    END LOOP;

    EXECUTE IMMEDIATE ('alter session enable parallel dml');

    gv_checkpoint := 'PKG_BCV_LOAD_DWH_DIM';
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Mart dataload - Completed');
  END MAIN;

   /**************************************************************************************************
   NAME:       PRC_LOAD_PRP_ACCOUNT_DIM
   PURPOSE:    PROCEDURE TO LOAD TBMZB_PRP_ACCOUNT_DIM TABLE 
   ***************************************************************************************************/
  PROCEDURE prc_load_prp_account_dim ( p_execid NUMBER ) AS

  BEGIN

   --ADDED BY BRIJ ON 5/23/2018 FOR DB GLOBAL METRIC REPORTING REQS
     MERGE INTO MZB_BCV_CORE.TMDM_CYCLE_START_END tgt using (
       SELECT  MZB_BATCH_ID,LOAD_DT,'MART' CYCLE,SYSDATE-(9/(24*60)) START_TIME  --WHY 9 MINS DIFF?
           FROM MZB_BCV_CORE.TMDM_BATCH
           WHERE MZB_BATCH_ID=(SELECT MAX(MZB_BATCH_ID) FROM MZB_BCV_CORE.TMDM_BATCH)
           )src
           ON (tgt.MZB_BATCH_ID=src.MZB_BATCH_ID
               and tgt.CYCLE=src.CYCLE ) 
       WHEN NOT MATCHED THEN 
       INSERT (MZB_BATCH_ID, LOAD_DT, CYCLE, START_TIME) 
       VALUES (src.MZB_BATCH_ID, src.LOAD_DT, src.CYCLE, src.START_TIME);

       COMMIT;

       MZB_BCV_LOAD.pkg_process.create_batch_exec_log (p_execid,'TMDM_CYCLE_START_END','INFO','MART Cyle START_TIME entry created in TMDM_CYCLE_START_END');



    gv_checkpoint := 'PRC_LOAD_PRP_ACCOUNT_DIM';
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Load tbmzb_prp_account_dim - Started');
    PRC_PROCESS_STATUS ('PRC_LOAD_PRP_ACCOUNT_DIM', 'R');

    /*
     CR007  - START
     1ST_DAY_PRP_PURCH_AMT = TOTAL ALL NET PURCHASE MADE THE FIRST DAY THE PRP ACCOUNT IS ACTIVATED
     1ST_DATE_PRP_ACTIVE = DATE THE PRP ACCOUNT WAS ACTIVATED
    */

    EXECUTE IMMEDIATE 'TRUNCATE TABLE temp_prp_account_sum_cr007 DROP STORAGE';

     INSERT /*+ APPEND NOLOGGING */ INTO  mzb_bcv_load.temp_prp_account_sum_cr007
      SELECT tt.trans_dt first_date_prp_active,
             SUM (tt.tender_amt) first_day_prp_purch_amt,
             'BOSCOVS CHARGE'  tender_cd,
             tt.hashed_account
        FROM mzb_bcv_ods.tbmzb_transaction_tender  tt
             JOIN (  SELECT MIN (trans_dt) trans_dt, hashed_account
                       FROM mzb_bcv_ods.tbmzb_transaction_tender 
                      WHERE tender_cd LIKE 'BOSCOVS CHARGE%'
                   GROUP BY hashed_account) tr
                 ON (    tt.trans_dt = tr.trans_dt
                     AND tt.hashed_account = tr.hashed_account 
                     )
    GROUP BY tt.hashed_account,
             tt.trans_dt;

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','tbmzb_prp_account_dim - CR007 records ' ||SQL%ROWCOUNT);

    COMMIT;

    /* CR007  - END */

    mzb_bcv_dwh.prc_trunc_table('tbmzb_prp_account_dim');

    INSERT /*+ PARALLEL(PA, 16) */ INTO mzb_bcv_dwh.tbmzb_prp_account_dim PA
     SELECT /*+ PARALLEL(P, 16) */ 
            p.hash_acct_no,
            p.mzb_indiv_id,
            DECODE(current_file_ind, 'Y', 'N', 'Y') purged_ind,
            DECODE(new_account_emp_id,'Y','Y','N','N','U') prp_deceased_ind,
            file_name,
            file_type,
            last_4_digits_acct_no,
            hash_real_previous_acct_no,
            person_id,
            acct_change_ind,
            open_date,
            p.first_name,
            p.middle_initial,
            p.last_name,
            p.first_name_2,
            p.middle_initial_2,
            p.last_name_2,
            p.dob,
            p.dob2,
            street_address,
            secondary_address,
            city,
            state,
            zip_code,
            zip_extension,
            country_code,
            phone_number,
            work_number,
            mobile_number,
            email_address,
            app_source_code,
            app_number,
            application_store,
            credit_term_number,
            logo,
            active_inactive_ind,
            account_ind_1,
            account_ind_2,
            account_ind_3,
            cycle_update_date,
            credit_limit,
            cycle_number,
            current_balance,
            open_to_buy,
            statement_insert,
            last_prp_return_date,
            last_prp_payment_date,
            mgn_id,
            e_statement_ind,
            statement_subscription_ind,
            close_date,
            return_mail_ind,
            phone_flag,
            number_cards_issued,
            language_indicator,
            prescreen_id, 
            ytd_prp_purchase_amt,
            ads_marketing_opt_out_ind,
            ads_do_not_mail_flag,
            ads_email_opt_in_ind,
            ads_email_marketing_ind,
            mobile_push_consent_ind,
            spam_indicator,
            sms_service_ind,
            sims_marketing_ind,
            new_account_emp_id,
            rewards_prog_id_number,
            rewards_member_id_number,
            current_total_points,
            current_bonus_points,
            current_adjustment_points,
            last_reward_date,
            last_prp_purch_dt,
            'MZB_BCV_LOAD', 
            SYSDATE, 
            'MZB_BCV_LOAD', 
            SYSDATE, 
            cr.first_date_prp_active, 
            cr.first_day_prp_purch_amt,
			NULL as FIRST_PURCHASE_DISCOUNT_AMT
       FROM mzb_bcv_ods.tbmzb_prp_account p,
            mzb_bcv_ods.tbmzb_individual ind, 
            mzb_bcv_load.temp_prp_account_sum_cr007 cr
      WHERE p.mzb_indiv_id = ind.mzb_indiv_id
        AND ind.mzb_indiv_id = ind.mzb_ref_indiv_id
        AND p.hash_acct_no = cr.hash_acct_no (+);

    COMMIT;
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Load tbmzb_prp_account_dim - Completed');

	/*CR-104 To load data in TBMZB_PRP_ACCOUNT_DIM.FIRST_PURCHASE_DISCOUNT_AMT column (newly added column at DWH layer as part of CR-104).*/

	EXECUTE IMMEDIATE 'TRUNCATE TABLE MZB_BCV_LOAD.TEMP_PRP_FIRST_PRCHS_DISCNT';

    INSERT INTO mzb_bcv_load.TEMP_PRP_FIRST_PRCHS_DISCNT 
	Select distinct drv.MZB_INDIV_ID, cpn.MZB_TRANS_ID, drv.trans_dt, cpn.FIRST_PURCHASE_DISCOUNT_AMT from 
	(Select MZB_TRANS_ID,TRANS_DT ,sum(COUPON_AMT) as FIRST_PURCHASE_DISCOUNT_AMT from mzb_bcv_ods.TBMZB_TRANSACTION_CPN where COUPON_CD = 98 group by MZB_TRANS_ID,TRANS_DT) cpn join  
	(Select A.MZB_TRANS_ID,A.MZB_INDIV_ID,TRUNC(A.trans_dt) as trans_dt FROM mzb_bcv_ods.tbmzb_transaction_header A
             join ( SELECT MAX (TRUNC(FIRST_DATE_PRP_ACTIVE)) as trans_dt, MZB_INDIV_ID FROM mzb_bcv_dwh.TBMZB_PRP_ACCOUNT_DIM where FIRST_DATE_PRP_ACTIVE IS NOT NULL GROUP BY MZB_INDIV_ID) B
             on A.MZB_INDIV_ID = B.MZB_INDIV_ID and A.trans_dt =B.trans_dt and A.trans_dt IS NOT NULL) drv -- To block the NULL data in date
             on cpn.MZB_TRANS_ID=drv.MZB_TRANS_ID;	
	COMMIT;

	MERGE INTO mzb_bcv_dwh.TBMZB_PRP_ACCOUNT_DIM TGT
	USING
	(Select MZB_INDIV_ID, TRANS_DT, sum(FIRST_PURCHASE_DISCOUNT_AMT) as FIRST_PURCHASE_DISCOUNT_AMT from mzb_bcv_load.TEMP_PRP_FIRST_PRCHS_DISCNT group by MZB_INDIV_ID, TRANS_DT) SRC 
	ON (TGT.MZB_INDIV_ID = SRC.MZB_INDIV_ID and TGT.FIRST_DATE_PRP_ACTIVE =SRC.TRANS_DT) 
	WHEN MATCHED
	THEN
	UPDATE
	SET TGT.FIRST_PURCHASE_DISCOUNT_AMT = SRC.FIRST_PURCHASE_DISCOUNT_AMT;

	pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','FIRST_PURCHASE_DISCOUNT_AMT updated '|| SQL%ROWCOUNT ||' records in TBMZB_PRP_ACCOUNT_DIM');
	COMMIT;
	/*CR-104 To load data in TBMZB_PRP_ACCOUNT_DIM.FIRST_PURCHASE_DISCOUNT_AMT column*/

    PRC_PROCESS_STATUS ('PRC_LOAD_PRP_ACCOUNT_DIM', 'C');

    MZB_BCV_DWH.PRC_GATHER_STATS ('TBMZB_PRP_ACCOUNT_DIM');

  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PRC_PROCESS_STATUS ('PRC_LOAD_PRP_ACCOUNT_DIM', 'E');
      mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'ERROR',' ERROR IN '|| gv_checkpoint|| ' '|| sqlerrm);

      raise_application_error(-20401,' ERROR IN  '|| gv_checkpoint|| ' '|| sqlerrm);

  END prc_load_prp_account_dim;

   /**************************************************************************************************
   NAME:       PRC_LOAD_INDIV_ADDRESS_DIM
   PURPOSE:    PROCEDURE TO LOAD TBMZB_INDIVIDUAL_ADDRESS_DIM TABLE 
   ***************************************************************************************************/
  PROCEDURE prc_load_indiv_address_dim ( p_execid NUMBER ) AS

  BEGIN
    gv_checkpoint := 'PRC_LOAD_INDIV_ADDRESS_DIM';
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Get Top 5 addresses for each indiv - Started');
    PRC_PROCESS_STATUS ('PRC_LOAD_INDIV_ADDRESS_DIM', 'R');

	--CR 97

	execute immediate 'truncate table TEMP_CAPI_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD';

    INSERT INTO TEMP_CAPI_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD
   SELECT CAPI_DIM.MZB_INDIV_ID AS MZB_INDIV_ID,
   CAPI_DIM.MZB_INDIV_ADDR_ID AS CAPI_MZB_INDIV_ADDR_ID,
   CAPI_DIM.SRC_UPDATED_DT as CAPI_SRC_UPDATED_DT,
   ADDR_HASH_KEY as CAPI_ADDR_HASH_KEY,
   CAPI_DIM.ZIP_CD as CAPI_ZIP_CD
   FROM MZB_BCV_DWH.TBMZB_INDIVIDUAL_ADDRESS_DIM CAPI_DIM
   JOIN MZB_BCV_ODS.TBMZB_INDIVIDUAL_ADDRESS ODS
   ON (CAPI_DIM.MZB_INDIV_ID=ODS.MZB_INDIV_ID AND CAPI_DIM.MZB_INDIV_ADDR_ID=ODS.MZB_INDIV_ADDR_ID)
   WHERE 
   CAPI_DIM.LAST_SRC_TYP_CD='CAPI'  AND CAPI_DIM.PRIMARY_IND='Y';


  execute immediate 'truncate table  TEMP_PRP_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD';

   INSERT INTO TEMP_PRP_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD
   select PRP_DIM.MZB_INDIV_ID as MZB_INDIV_ID,
PRP_DIM.MZB_INDIV_ADDR_ID as PRP_MZB_INDIV_ADDR_ID,
PRP_DIM.SRC_UPDATED_DT as PRP_SRC_UPDATED_DT,
ADDR_HASH_KEY as PRP_ADDR_HASH_KEY,
PRP_DIM.ZIP_CD as PRP_ZIP_CD
FROM 
(SELECT * FROM MZB_BCV_DWH.TBMZB_INDIVIDUAL_ADDRESS_DIM where LAST_SRC_TYP_CD='PROPRTRY' AND PRIMARY_IND <> 'Y'
AND  (MZB_INDIV_ADDR_ID,MZB_INDIV_ID) in (select MZB_INDIV_ADDR_ID,MZB_INDIV_ID from
(
select MZB_INDIV_ADDR_ID,MZB_INDIV_ID,RANK()  over(partition by MZB_INDIV_ID order by SRC_UPDATED_DT desc) as rnk
from MZB_BCV_DWH.TBMZB_INDIVIDUAL_ADDRESS_DIM where LAST_SRC_TYP_CD='PROPRTRY' ) a
where rnk=1)) PRP_DIM
JOIN MZB_BCV_ODS.TBMZB_INDIVIDUAL_ADDRESS PRP_ODS
ON (PRP_DIM.MZB_INDIV_ID=PRP_ODS.MZB_INDIV_ID AND PRP_DIM.MZB_INDIV_ADDR_ID=PRP_ODS.MZB_INDIV_ADDR_ID)
WHERE PRP_DIM.MZB_INDIV_ID IN (SELECT MZB_INDIV_ID FROM TEMP_CAPI_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD);


   update TEMP_PRP_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD a
   set MZB_INDIV_ID=
(select mzb_ref_indiv_id from mzb_bcv_ods.tbmzb_individual b
where a.MZB_INDIV_ID=b.mzb_indiv_id and
b.mzb_indiv_id <> b.mzb_ref_indiv_id)
where exists
(select mzb_ref_indiv_id from mzb_bcv_ods.tbmzb_individual b
where a.MZB_INDIV_ID=b.mzb_indiv_id and
b.mzb_indiv_id <> b.mzb_ref_indiv_id);



update TEMP_CAPI_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD a
set MZB_INDIV_ID=
(select mzb_ref_indiv_id from mzb_bcv_ods.tbmzb_individual b
where a.MZB_INDIV_ID=b.mzb_indiv_id and
b.mzb_indiv_id <> b.mzb_ref_indiv_id)
where exists
(select mzb_ref_indiv_id from mzb_bcv_ods.tbmzb_individual b
where a.MZB_INDIV_ID=b.mzb_indiv_id and
b.mzb_indiv_id <> b.mzb_ref_indiv_id);

    commit;

	pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','TEMP_PRP_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD and TEMP_CAPI_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD loaded');

    -- GET THE TOP 5 ADDRESSES FOR EACH INDIVIDUAL AND THE ONE WITH RANK ONE IS MARKED AS PRIMARY ADDRESS
    dropobject('temp_addr_dim','TABLE');

    EXECUTE IMMEDIATE 
      'CREATE TABLE temp_addr_dim NOLOGGING PARALLEL AS
         SELECT * 
           FROM (
                 SELECT /*+ PARALLEL(ia, 16) */ 
                        mzb_indiv_addr_id,
                        mzb_indiv_id,
                        row_number() OVER(PARTITION BY mzb_indiv_id 
                                          ORDER BY DECODE (mail_valid_ind, ''Y'', 1, ''N'', 0, -1) DESC NULLS LAST,
                                                   CASE WHEN ia.last_src_typ_cd = ''CAPI'' OR 
                                                            (ia.last_src_typ_cd = ''PROPRTRY'' AND cycle_update_dt >= ADD_MONTHS(SYSDATE,-6))
                                                        THEN 1 
                                                        ELSE 2 END ASC NULLS LAST,
                                                   DECODE(NCOA_IND,''Y'',1,2) ASC NULLS LAST,     
                                                   NCOA_MOVE_DT DESC NULLS LAST, -- AS PER JIRA TICKET 232. 
                                                   DECODE(ia.src_typ_cd,''NCOA'',1,2) NULLS LAST,
                                                   src_updated_dt DESC NULLS LAST,
                                                   SUBSTR(mailability_score, 1, 1) ASC NULLS LAST,
                                                   src.name_address_src_rnk ASC NULLS LAST,
                                                   mzb_indiv_addr_id DESC
                                                  ) addr_rnk
                  FROM mzb_bcv_ods.tbmzb_individual_address ia
                  LEFT OUTER JOIN mzb_bcv_ods.tbmzb_source src ON ia.src_typ_cd = src.src_typ_cd           
                ) 
            WHERE addr_rnk <= 5
            ';

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Loading top 5 addresses into addr dim - Started');

    mzb_bcv_dwh.prc_trunc_table('tbmzb_individual_address_dim');

    EXECUTE IMMEDIATE '                 
    INSERT /*+ PARALLEL(IAD, 16) */ INTO mzb_bcv_dwh.tbmzb_individual_address_dim IAD
     SELECT /*+ PARALLEL(ia, 16) */
            ia.mzb_indiv_addr_id,
            ia.mzb_indiv_id,
            ia.src_typ_cd,
            DECODE(ta.addr_rnk, 1, ''Y'', ''N'') primary_ind,
            ia.last_src_typ_cd,
            addr1,
            addr2,
            city_nm,
            state_cd,
            zip_cd,
            zip4_cd,
            country_cd,
            latitude,
            longitude,
            supp_mps_pander,
            supp_dts_pander,
            supp_off_pander,
            supp_bus_pander,
            supp_fds_pander,
            supp_dec_pander,
            supp_rel_pander,
            supp_ext_pander,
            supp_col_pander,
            supp_mil_pander,
            supp_trl_pander,
            supp_ret_pander,
            supp_nur_pander,
            supp_cli_pander,
            supp_dba_pander,
            supp_aca_pander,
            mailability_score,
            address_type,
            mail_valid_ind,
            NVL(mail_optin_ind,''U'') mail_optin_ind,
            mail_optin_updated_dt,
            mail_optin_src_typ_cd,
            carrier_route_cd,
            line_of_travel,
            lot_sortation_num,
            prestige_city_nm_ind,
            dpv,
            ncoa_move_dt,
            ncoa_ind,
            last_ncoa_dt,
            last_demo_append_dt,
            census_tract,
            census_block,
            census_county,
            zip_addon_dpv,
            mailable_ind,
            ia.src_created_dt,
            ia.src_updated_dt,
            ''MZB_BCV_LOAD'', 
            SYSDATE, 
            ''MZB_BCV_LOAD'', 
            SYSDATE,
            ia.resident_id,
            ia.np_sub_opt_ind,
            ia.np_sub_opt_ind_dt,
            ia.newspaper_name1,
            ia.newspaper_name2
       FROM mzb_bcv_ods.tbmzb_individual_address ia,
            mzb_bcv_ods.tbmzb_individual ind,
            temp_addr_dim ta
      WHERE ind.mzb_indiv_id = ind.mzb_ref_indiv_id
        AND ind.mzb_indiv_id = ia.mzb_indiv_id
        AND ia.mzb_indiv_addr_id = ta.mzb_indiv_addr_id
        ';

    COMMIT;

    execute immediate 'truncate table TEMP_FINAL_ROWS_TO_UPDATE';

insert into TEMP_FINAL_ROWS_TO_UPDATE
select 
new.MZB_INDIV_ID as PRP_MZB_INDIV_ID,
new.PRP_ADDR_HASH_KEY as PRP_ADDR_HASH_KEY_NEW,
new.CAPI_ADDR_HASH_KEY as CAPI_ADDR_HASH_KEY

from TEMP_PRP_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD hist join
(
select DIM.MZB_INDIV_ID as MZB_INDIV_ID,
ODS.ADDR_HASH_KEY as PRP_ADDR_HASH_KEY,
CAPI.CAPI_ADDR_HASH_KEY as CAPI_ADDR_HASH_KEY,
DIM.ZIP_CD as PRP_ZIP_CD
from MZB_BCV_DWH.TBMZB_INDIVIDUAL_ADDRESS_DIM DIM
join MZB_BCV_ODS.TBMZB_INDIVIDUAL_ADDRESS ODS on (DIM.MZB_INDIV_ID=ODS.MZB_INDIV_ID AND DIM.MZB_INDIV_ADDR_ID=ODS.MZB_INDIV_ADDR_ID)
join TEMP_CAPI_INDIVIDUAL_ADDRESS_DIM_PRIOR_LOAD CAPI ON DIM.MZB_INDIV_ID=CAPI.MZB_INDIV_ID
where DIM.LAST_SRC_TYP_CD='PROPRTRY' and DIM.PRIMARY_IND='Y' 
) new
on (new.PRP_ADDR_HASH_KEY=hist.PRP_ADDR_HASH_KEY and new.PRP_ZIP_CD=hist.PRP_ZIP_CD);


update MZB_BCV_DWH.TBMZB_INDIVIDUAL_ADDRESS_DIM
set PRIMARY_IND='N'
where MZB_INDIV_ID in (select PRP_MZB_INDIV_ID from TEMP_FINAL_ROWS_TO_UPDATE);


update MZB_BCV_DWH.TBMZB_INDIVIDUAL_ADDRESS_DIM address
set  PRIMARY_IND='Y'
where exists
(select PRP_MZB_INDIV_ID,MZB_INDIV_ADDR_ID from
(select PRP_MZB_INDIV_ID,MZB_INDIV_ADDR_ID from TEMP_FINAL_ROWS_TO_UPDATE final
join MZB_BCV_ODS.TBMZB_INDIVIDUAL_ADDRESS ODS
ON (address.MZB_INDIV_ID=ODS.MZB_INDIV_ID AND ODS.ADDR_HASH_KEY=final.CAPI_ADDR_HASH_KEY)) final1
where 
address.MZB_INDIV_ID=final1.PRP_MZB_INDIV_ID and address.MZB_INDIV_ADDR_ID=final1.MZB_INDIV_ADDR_ID);

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Loading top 5 addresses into addr dim - Completed');
    PRC_PROCESS_STATUS ('PRC_LOAD_INDIV_ADDRESS_DIM', 'C');

    MZB_BCV_DWH.PRC_GATHER_STATS ('TBMZB_INDIVIDUAL_ADDRESS_DIM');

	--CR 97



  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PRC_PROCESS_STATUS ('PRC_LOAD_INDIV_ADDRESS_DIM', 'E');
      mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'ERROR',' ERROR IN '|| gv_checkpoint|| ' '|| sqlerrm);

      raise_application_error(-20401,' ERROR IN  '|| gv_checkpoint|| ' '|| sqlerrm);

  END prc_load_indiv_address_dim;

   /**************************************************************************************************
   NAME:       PRC_LOAD_INDIVIDUAL_DIM
   PURPOSE:    PROCEDURE TO LOAD TBMZB_INDIVIDUAL_DIM TABLE 
   ***************************************************************************************************/
  PROCEDURE prc_load_individual_dim ( p_execid NUMBER ) AS

  BEGIN
    gv_checkpoint := 'PRC_LOAD_INDIVIDUAL_DIM';
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Loading individual dim - Started');

    PRC_PROCESS_STATUS ('PRC_LOAD_INDIVIDUAL_DIM', 'R');

    mzb_bcv_dwh.prc_trunc_table('tbmzb_individual_dim');

    INSERT /*+ APPEND NOLOGGING PARALLEL(16) */ INTO mzb_bcv_dwh.tbmzb_individual_dim
       SELECT DISTINCT ind.mzb_indiv_id,
              ind.mzb_hh_id,
              prefix_txt,
              first_nm,
              middle_initial,
              last_nm,
              suffix_txt,
              birth_dt,
              NVL(gndr_cd,'U'),
              vulgar_ind,
              NVL(deceased_ind,'U'),
              deceased_dt,
              -- PHONE NUMBERS WILL BE UPDATED FROM TBMZB_PHONE
              NULL home_phone_num,
              NULL mobile_phone_num,
              NULL work_phone_num,
              NVL(supp_all_mkt_ind,'U'),
              supp_all_mkt_ind_src_typ_cd,
              supp_all_mkt_ind_updated_dt,
              global_mail_mktg_pref_dt,
              NVL(global_mail_mktg_pref_ind,'U'),
              global_mail_mktg_pref_src,
              global_email_mktg_pref_dt,
              NVL(global_email_mktg_pref_ind,'U'),
              global_email_mktg_pref_src,
              global_phone_mktg_pref_dt,
              NVL(global_phone_mktg_pref_ind,'U'),
              global_phone_mktg_pref_src,
              global_push_mktg_pref_dt,
              NVL(global_push_mktg_pref_ind,'U'),
              global_push_mktg_pref_src,
              global_mobile_mktg_pref_dt,
              NVL(global_mobile_mktg_pref_ind,'U'),
              global_mobile_mktg_pref_src,
              NVL(fragrance_mktg_supp_ind,'U'),
              fragrance_mktg_supp_dt,
              NVL(em_for_her,'U'),
              NVL(em_beauty,'U'),
              NVL(em_shoes,'U'),
              NVL(em_for_him,'U'),
              NVL(em_kids_and_toys,'U'),
              NVL(em_homestore,'U'),
              NVL(em_bed_bath,'U'),
              -- EMPLOYEE DETAILS WILL BE UPDATED FROM TBMZB_PAYROLL
              'N' employee_ind,
              NULL employee_number,
              NULL employee_store,
              NULL employee_department,
              NULL employee_hire_date,
              NULL employee_termination_dt,
              NULL prospect_ind,
              NVL2(sl.mzb_indiv_id, 'Y', 'N') seed_ind,
              NVL2(rh.mzb_indiv_id, 'Y', 'N') registry_ind,
              rh.last_registry_dt,
              -- PRP FIELDS WILL BE UPDATED FROM TBMZB_PRP_ACCOUNT_DIM
              'N' prp_account_ind,
              NULL prp_account_open_dt,
              NULL prp_account_close_dt,
              NULL prp_purged_ind,
              NULL prp_deceased_ind,
              -- MAILABLE_IND WILL BE UPDATED FROM TBMZB_INDIVIDUAL_ADDRESS
              'N' mailable_ind,
              -- EMAILABLE_IND WILL BE UPDATED FROM TBMZB_EMAIL
              'N' emailable_ind,
              NULL telemarket_ind,
              adr.ce_household_status_code,
              adr.ce_family_income_detector_code,
              adr.ce_home_value_code,
              adr.ce_children_present_flag,
              to_number(adr.ce_selected_age) ce_selected_age,
              adr.cc_group_code,
              ind.src_typ_cd,
              ind.src_created_dt,
              ind.src_updated_dt,
              ind.last_src_typ_cd,
              'MZB_BCV_LOAD', 
              SYSDATE, 
              'MZB_BCV_LOAD', 
              SYSDATE, 
              ind.service_source_cd,
              CASE
                    WHEN adr.cc_group_code = 'B' THEN 'AFRICAN AMERICAN'
                    WHEN adr.cc_group_code in ('A','C','F','P') THEN 'ASIAN'
                    WHEN adr.cc_group_code in ('E','S','W','M')THEN 'CAUCASIAN'
                    WHEN adr.cc_group_code ='H' THEN  'HISPANIC'
                    WHEN adr.cc_group_code ='J' THEN 'JEWISH'
                    WHEN adr.cc_group_code ='I' THEN 'MIDDLE EASTERN'
                    WHEN adr.cc_group_code ='N' THEN 'NATIVE AMERICAN'
                    WHEN adr.cc_group_code in ('X','Z') THEN 'OTHER'
                    WHEN adr.cc_group_code IS NULL THEN 'UNCODED'
                    ELSE adr.cc_group_code
              END as ETHNIC_GROUP_NM,
              ind.np_sub_opt_ind,
			  ind.np_sub_opt_ind_dt,
              ind.military_discount_id,
              ind.record_status,
              ind.expiration_dt,
              NVL(adr.resident_id,-1) resident_id,
              NULL employee_clock_id,
              NULL AGE_GRP,
              NULL GENERATIONAL_COHORT
         FROM mzb_bcv_ods.tbmzb_individual ind
         LEFT OUTER JOIN (SELECT iad.mzb_indiv_id, ia.ce_household_status_code,ia.ce_family_income_detector_code,ia.ce_home_value_code,ia.ce_children_present_flag,
                                 ia.ce_selected_age,ia.cc_group_code,iad.mailable_ind,iad.resident_id
                            FROM mzb_bcv_dwh.tbmzb_individual_address_dim iad,
                                 mzb_bcv_ods.tbmzb_individual_address ia 
                           WHERE iad.primary_ind = 'Y' 
                             AND iad.mzb_indiv_addr_id = ia.mzb_indiv_addr_id ) adr
              ON ind.mzb_indiv_id = adr.mzb_indiv_id
         LEFT OUTER JOIN (SELECT mzb_indiv_id, MAX(updated_dt) FROM mzb_bcv_ods.tbmzb_seed_list GROUP BY mzb_indiv_id) sl
              ON ind.mzb_indiv_id = sl.mzb_indiv_id
         LEFT OUTER JOIN (SELECT mzb_indiv_id, MAX(registry_create_dt) last_registry_dt FROM mzb_bcv_ods.tbmzb_registry_header GROUP BY mzb_indiv_id) rh 
              ON ind.mzb_indiv_id = rh.mzb_indiv_id
        WHERE ind.mzb_indiv_id = ind.mzb_ref_indiv_id;

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Inserted '|| SQL%ROWCOUNT ||' records in tbmzb_individual_dim');
    COMMIT;

    UPDATE /*+ PARALLEL(IND,16)*/  mzb_bcv_dwh.tbmzb_individual_dim ind
       SET mailable_ind = 'Y'
    WHERE EXISTS (SELECT 1
                    FROM mzb_bcv_ods.tbmzb_individual_address ia
                  WHERE ia.mailable_ind = 'Y'
                    AND ind.mzb_indiv_id = ia.mzb_indiv_id
                  );

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Updated mailable_ind for '|| SQL%ROWCOUNT ||' records');
    COMMIT; 

    UPDATE /*+ PARALLEL(IND,16)*/  mzb_bcv_dwh.tbmzb_individual_dim ind
       SET emailable_ind = 'Y'
    WHERE EXISTS (SELECT 1
                    FROM mzb_bcv_ods.tbmzb_email te, 
                         mzb_bcv_ods.tbmzb_individual_email ie
                  WHERE te.mzb_email_id = ie.mzb_email_id
                    AND te.emailable_ind = 'Y'
                    AND ind.mzb_indiv_id = ie.mzb_indiv_id
                  );

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Updated emailable_ind for '|| SQL%ROWCOUNT ||' records');
    COMMIT;  

    -- UPDATE PRP ACCOUNT DETAILS
    MERGE /*+APPEND PARALLEL(IND,16)*/ INTO mzb_bcv_dwh.tbmzb_individual_dim ind
    USING (SELECT * FROM (
             SELECT mzb_indiv_id,
                    open_date,
                    close_date,
                    purged_ind,
                    prp_deceased_ind,
                    row_number() OVER(PARTITION BY mzb_indiv_id 
                                      ORDER BY DECODE(pa.purged_ind, 'N', 1, 0) DESC NULLS LAST,
                                               DECODE(close_date, NULL, 1, 0) DESC NULLS LAST,
                                               open_date ASC NULLS LAST,
                                               last_prp_purch_dt DESC NULLS LAST) prp_rnk                                             
               FROM mzb_bcv_dwh.tbmzb_prp_account_dim pa )
            WHERE prp_rnk = 1
           ) A
    ON (ind.mzb_indiv_id = A.mzb_indiv_id)
    WHEN MATCHED THEN
       UPDATE SET prp_account_ind = CASE WHEN A.purged_ind = 'N' AND A.close_date IS NULL THEN 'Y' ELSE 'N' END,
                  prp_account_open_dt = open_date,
                  prp_account_close_dt = close_date,
                  prp_purged_ind = purged_ind,
                  prp_deceased_ind = NVL(A.prp_deceased_ind, ind.prp_deceased_ind);

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Updated PRP data for '|| SQL%ROWCOUNT ||' records');
    COMMIT;  

    -- UPDATE PAYROLL DETAILS
    MERGE /*+APPEND PARALLEL(IND,16)*/ INTO mzb_bcv_dwh.tbmzb_individual_dim ind
    USING (SELECT * FROM (
             SELECT mzb_indiv_id,
                    DECODE(pa.current_file_ind, 'Y','Y','N') employee_ind, -- AS PER JIRA TICKET 236
                    employee_num,
                    source_store_number,
                    input_phone_4,
                    source_create_dt,
                    employee_termination_date,
                    employee_clock_id,
                    row_number() OVER(PARTITION BY mzb_indiv_id 
                                      ORDER BY DECODE(pa.current_file_ind, 'Y', 1, 0) DESC NULLS LAST) pa_rnk                                             
               FROM mzb_bcv_ods.tbmzb_payroll pa )
            WHERE pa_rnk = 1
           ) A
    ON (ind.mzb_indiv_id = A.mzb_indiv_id)
    WHEN MATCHED THEN
       UPDATE SET employee_ind      =    NVL(A.employee_ind, 'N'),
                  employee_number    =    A.employee_num,
                  employee_store    =    A.source_store_number,
                  employee_department    =    A.input_phone_4,
                  employee_hire_date    =    A.source_create_dt,
                  employee_termination_dt    =    A.employee_termination_date,
                  employee_clock_id         = A.employee_clock_id
      ;

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Updated Payroll data for '|| SQL%ROWCOUNT ||' records');
    COMMIT; 

    -- UPDATE PHONE NUMBERS FROM TBMZB_PHONE
    MERGE /*+APPEND PARALLEL(IND,16)*/ INTO mzb_bcv_dwh.tbmzb_individual_dim ind
    USING (SELECT mzb_indiv_id, 
                  MAX(CASE WHEN phone_typ_cd = 'H' THEN phone_num ELSE NULL END) home_phone_num,
                  MAX(CASE WHEN phone_typ_cd = 'C' THEN phone_num ELSE NULL END) mobile_phone_num,
                  MAX(CASE WHEN phone_typ_cd = 'W' THEN phone_num ELSE NULL END) work_phone_num,
                  MAX(CASE WHEN phone_typ_cd = 'O' THEN phone_num ELSE NULL END) other_phone_num
             FROM (
               SELECT mzb_indiv_id,
                      phone_typ_cd,
                      phone_num,
                      row_number() OVER(PARTITION BY ip.mzb_indiv_id, phone_typ_cd 
                                            ORDER BY ip.src_phone_updated_dt DESC NULLS LAST,
                                                     src.eml_phone_src_rnk ASC NULLS LAST) prp_rnk                                             
                 FROM mzb_bcv_ods.tbmzb_phone ph,
                      mzb_bcv_ods.tbmzb_individual_phone ip
                      LEFT OUTER JOIN mzb_bcv_ods.tbmzb_source src ON ip.src_typ_cd = src.src_typ_cd
                WHERE ph.mzb_phone_id = ip.mzb_phone_id
                  AND NVL(mzb_phone_valid_ind, 'Y') <> 'N'
                  AND NVL(phone_optin_ind, 'Y') <> 'N')
            WHERE prp_rnk = 1
            GROUP BY mzb_indiv_id
           ) A
    ON (ind.mzb_indiv_id = A.mzb_indiv_id)
    WHEN MATCHED THEN
       UPDATE SET home_phone_num = NVL(A.home_phone_num, A.other_phone_num),
                  mobile_phone_num = A.mobile_phone_num,
                  work_phone_num = A.work_phone_num;


            EXECUTE IMMEDIATE 'TRUNCATE TABLE TEMP_FIRST_LAST_NAME_NULL';

--CR 96

INSERT INTO TEMP_FIRST_LAST_NAME_NULL
select 
indiv.MZB_INDIV_ID,
canonical.FIRST_NAME,
canonical.MIDDLE_NAME,
canonical.LAST_NAME,
canonical.SUFFIX,
max(SOURCE_DT) as SOURCE_DT

from mzb_bcv_dwh.tbmzb_individual_dim  indiv
join mzb_bcv_ods.tbmzb_individual_mcd indiv_mcd
on indiv.MZB_INDIV_ID=indiv_mcd.MZB_INDIV_ID
--join mzb_bcv_stg.stg_customer_mcd_matched_hist mcd_matched
join (select ENTERPRISEID, SEQ_NO from mzb_bcv_stg.stg_customer_mcd_matched_hist hist UNION 
select ENTERPRISEID, SEQ_NO from mzb_bcv_stg.stg_customer_mcd_matched_hist_incr new)
mcd_matched -- YP : 06/04 added part of pyspark migration
on indiv_mcd.ENTERPRISE_ID=mcd_matched.ENTERPRISEID
join mzb_bcv_stg.stg_bcv_source_canonical_hist canonical
on canonical.source_record_id=mcd_matched.SEQ_NO
left join mzb_bcv_ods.TBMZB_VULGAR_WORDS vulgar_fisrt
on canonical.FIRST_NAME=vulgar_fisrt.WORD
left join mzb_bcv_ods.TBMZB_VULGAR_WORDS vulgar_last
on canonical.LAST_NAME=vulgar_last.WORD
where (indiv.last_nm is null or indiv.first_nm is null) and indiv.src_typ_cd in ('PROPRTRY','EMPLOYEE') 
and (canonical.first_name is not null or canonical.last_name is not null)
and (vulgar_fisrt.WORD is NULL and vulgar_last.WORD is NULL)
group by
indiv.MZB_INDIV_ID,
canonical.FIRST_NAME,
canonical.MIDDLE_NAME,
canonical.LAST_NAME,
canonical.SUFFIX;



    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','TEMP_FIRST_LAST_NAME_NULL for '|| SQL%ROWCOUNT ||' records');
    COMMIT;  

merge into mzb_bcv_dwh.tbmzb_individual_dim dim
using
(
select MZB_INDIV_ID,FIRST_NAME,MIDDLE_NAME,LAST_NAME,SUFFIX from
(select MZB_INDIV_ID,FIRST_NAME,MIDDLE_NAME,LAST_NAME,SUFFIX,
ROW_NUMBER() OVER(partition by MZB_INDIV_ID order by SOURCE_DT desc) as rnk
from TEMP_FIRST_LAST_NAME_NULL) where rnk=1
)  TEMP_FIRST_LAST_NAME_NULL
ON  (dim.MZB_INDIV_ID=TEMP_FIRST_LAST_NAME_NULL.MZB_INDIV_ID)
when matched then
update set FIRST_NM=NVL(dim.FIRST_NM,TEMP_FIRST_LAST_NAME_NULL.FIRST_NAME),
 LAST_NM=NVL(dim.LAST_NM,TEMP_FIRST_LAST_NAME_NULL.LAST_NAME),
 MIDDLE_INITIAL=NVL(dim.MIDDLE_INITIAL,TEMP_FIRST_LAST_NAME_NULL.MIDDLE_NAME),
SUFFIX_TXT=NVL(dim.SUFFIX_TXT,TEMP_FIRST_LAST_NAME_NULL.SUFFIX)
where dim.src_typ_cd in ('PROPRTRY','EMPLOYEE');      

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Updated phone numbers for '|| SQL%ROWCOUNT ||' records');
    COMMIT;  

    /*CODE ADDED BY TEJASWINI FOR CR -120 */

    MERGE  INTO mzb_bcv_dwh.tbmzb_individual_dim ind
    USING (  SELECT mzb_indiv_id FROM  (select A.mzb_indiv_id ,  row_number() OVER(PARTITION BY A.mzb_indiv_id 
                                      ORDER BY RECENCY_DT  ) pa_rnk      
                                      from MZB_BCV_DWH.TBMZB_INDIVIDUAL_ADDRESS_DIM A
join MZB_BCV_DWH.TBMZB_INDIVIDUAL_FCT  b on a.MZB_INDIV_ID = b.MZB_INDIV_ID
where STATE_CD = 'VA' AND PRIMARY_IND = 'Y' and  (TO_CHAR(RECENCY_DT,'YYYY' ) < '2018' or RECENCY_DT is null) )
WHERE pa_rnk = 1)
src
    ON (ind.mzb_indiv_id = src.mzb_indiv_id)
    WHEN MATCHED THEN
           UPDATE SET       SUPP_ALL_MKT_IND = 'Y',
           supp_all_mkt_ind_updated_dt = SYSDATE,
           SUPP_ALL_MKT_IND_SRC_TYP_CD = 'VAPRIVACY';

        pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Updated SUPP_ALL_MKT_IND details for '|| SQL%ROWCOUNT ||' records');
    COMMIT;  


    UPDATE MZB_BCV_DWH.TBMZB_INDIVIDUAL_DIM
       SET EMPLOYEE_NUMBER = 262773, 
           EMPLOYEE_STORE = '00000051', 
           EMPLOYEE_CLOCK_ID = '000000102357', 
           EMPLOYEE_HIRE_DATE = '05-FEB-2001', 
           EMPLOYEE_DEPARTMENT = '0581',
           EMPLOYEE_IND = 'Y'
       WHERE MZB_INDIV_ID = 1010232706;
       COMMIT;

--code for CR#108 start
BEGIN     
UPDATE MZB_BCV_DWH.TBMZB_INDIVIDUAL_DIM D
SET D.AGE_GRP = 
    (CASE WHEN D.CE_SELECTED_AGE >= 18 AND D.CE_SELECTED_AGE <= 24 THEN '18-24'
		  WHEN D.CE_SELECTED_AGE >= 25 AND D.CE_SELECTED_AGE <= 34 THEN '25-34'
          WHEN D.CE_SELECTED_AGE >= 35 AND D.CE_SELECTED_AGE <= 49 THEN '35-49'
          WHEN D.CE_SELECTED_AGE >= 50 AND D.CE_SELECTED_AGE <= 64 THEN '50-64'
          WHEN D.CE_SELECTED_AGE >= 65 AND D.CE_SELECTED_AGE <= 74 THEN '65-74'
          WHEN D.CE_SELECTED_AGE >=75  THEN '75+'
     ELSE NULL END)
	 WHERE (D.DECEASED_IND <> 'Y' OR D.DECEASED_IND IS NULL);     
     COMMIT;
EXCEPTION 
WHEN OTHERS THEN
NULL;
END;
--code for CR#108 end

--CR-156 addition of GENERATIONAL_COHORT 

MERGE INTO MZB_BCV_DWH.TBMZB_INDIVIDUAL_DIM target
USING (
    SELECT 
        MZB_INDIV_ID,
        CASE
            WHEN BIRTH_DT IS NOT NULL THEN
                CASE
                    WHEN EXTRACT(YEAR FROM BIRTH_DT) BETWEEN 1883 AND 1900 THEN 'Lost Generation'
                    WHEN EXTRACT(YEAR FROM BIRTH_DT) BETWEEN 1901 AND 1927 THEN 'Greatest Generation'
                    WHEN EXTRACT(YEAR FROM BIRTH_DT) BETWEEN 1928 AND 1945 THEN 'Silent Generation'
                    WHEN EXTRACT(YEAR FROM BIRTH_DT) BETWEEN 1946 AND 1964 THEN 'Baby Boomers'
                    WHEN EXTRACT(YEAR FROM BIRTH_DT) BETWEEN 1965 AND 1980 THEN 'Generation X'
                    WHEN EXTRACT(YEAR FROM BIRTH_DT) BETWEEN 1981 AND 1996 THEN 'Millennials'
                    WHEN EXTRACT(YEAR FROM BIRTH_DT) BETWEEN 1997 AND 2012 THEN 'Generation Z'
                    WHEN EXTRACT(YEAR FROM BIRTH_DT) >= 2013 THEN 'Generation Alpha'
                    ELSE NULL
                END
            WHEN CE_SELECTED_AGE IS NOT NULL THEN
                CASE
                    WHEN (EXTRACT(YEAR FROM CURRENT_DATE) - CE_SELECTED_AGE) BETWEEN 1883 AND 1900 THEN 'Lost Generation'
                    WHEN (EXTRACT(YEAR FROM CURRENT_DATE) - CE_SELECTED_AGE) BETWEEN 1901 AND 1927 THEN 'Greatest Generation'
                    WHEN (EXTRACT(YEAR FROM CURRENT_DATE) - CE_SELECTED_AGE) BETWEEN 1928 AND 1945 THEN 'Silent Generation'
                    WHEN (EXTRACT(YEAR FROM CURRENT_DATE) - CE_SELECTED_AGE) BETWEEN 1946 AND 1964 THEN 'Baby Boomers'
                    WHEN (EXTRACT(YEAR FROM CURRENT_DATE) - CE_SELECTED_AGE) BETWEEN 1965 AND 1980 THEN 'Generation X'
                    WHEN (EXTRACT(YEAR FROM CURRENT_DATE) - CE_SELECTED_AGE) BETWEEN 1981 AND 1996 THEN 'Millennials'
                    WHEN (EXTRACT(YEAR FROM CURRENT_DATE) - CE_SELECTED_AGE) BETWEEN 1997 AND 2012 THEN 'Generation Z'
                    WHEN (EXTRACT(YEAR FROM CURRENT_DATE) - CE_SELECTED_AGE) >= 2013 THEN 'Generation Alpha'
                    ELSE NULL
                END
            ELSE NULL
        END AS GENERATIONAL_COHORT
    FROM MZB_BCV_DWH.TBMZB_INDIVIDUAL_DIM
) source
ON (target.MZB_INDIV_ID = source.MZB_INDIV_ID)
WHEN MATCHED THEN 
    UPDATE SET target.GENERATIONAL_COHORT = source.GENERATIONAL_COHORT;

pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Updated GENERATIONAL_COHORT details for '|| SQL%ROWCOUNT ||' records');
    COMMIT;  
------------------
    PRC_PROCESS_STATUS ('PRC_LOAD_INDIVIDUAL_DIM', 'C');

    MZB_BCV_DWH.PRC_GATHER_STATS ('TBMZB_INDIVIDUAL_DIM');

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Loading individual dim - Completed');

  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PRC_PROCESS_STATUS ('PRC_LOAD_INDIVIDUAL_DIM', 'E');
      mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'ERROR',' ERROR IN '|| gv_checkpoint|| ' '|| sqlerrm);

      raise_application_error(-20401,' ERROR IN  '|| gv_checkpoint|| ' '|| sqlerrm);



  END prc_load_individual_dim;   

   /**************************************************************************************************
   NAME:       PRC_LOAD_INDIV_EMAIL_DIM
   PURPOSE:    PROCEDURE TO LOAD TBMZB_INDIV_EMAIL_DIM TABLE 
   ***************************************************************************************************/
  PROCEDURE prc_load_indiv_email_dim ( p_execid NUMBER ) AS

  BEGIN
    gv_checkpoint := 'PRC_LOAD_INDIV_EMAIL_DIM';
    PRC_PROCESS_STATUS ('PRC_LOAD_INDIV_EMAIL_DIM', 'R');
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Get Top 5 email ids for each indiv - Started');

    -- GET THE TOP 5 ADDRESSES FOR EACH INDIVIDUAL AND THE ONE WITH RANK ONE IS MARKED AS PRIMARY ADDRESS
    dropobject('temp_email_dim','TABLE');

    EXECUTE IMMEDIATE 
      'CREATE TABLE temp_email_dim NOLOGGING PARALLEL AS
         SELECT * 
           FROM (
                 SELECT /*+ PARALLEL(e, 16) */ 
                        mzb_indiv_email_id,
                        e.mzb_email_id,
                        mzb_indiv_id,
                        email_valid_ind,
                        email_optin_ind,
                        bounce_ind,
                        ie.src_email_created_dt,
                        ie.src_typ_cd,
                        emailable_ind,
                        eml_phone_src_rnk,
                        row_number() OVER(PARTITION BY ie.mzb_indiv_id 
                                          ORDER BY DECODE (email_valid_ind, ''Y'', 1, ''N'', 0, -1) DESC NULLS LAST,
                                                   DECODE (NVL(email_optin_ind,''U''), ''Y'', 2, ''U'',2, 0) DESC NULLS LAST,
                                                   DECODE(bounce_ind, ''Y'', 0, 1) DESC NULLS LAST,
                                                   ie.src_email_updated_dt DESC NULLS LAST,
                                                   src.eml_phone_src_rnk ASC NULLS LAST,
                                                   e.email_addr ASC NULLS LAST
                                          ) email_rnk
                  FROM mzb_bcv_ods.tbmzb_email e,
                       mzb_bcv_ods.tbmzb_individual_email ie
                       LEFT OUTER JOIN mzb_bcv_ods.tbmzb_source src ON ie.src_typ_cd = src.src_typ_cd
                 WHERE e.mzb_email_id = ie.mzb_email_id  
                ) 
            WHERE email_rnk <= 5
            ';

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Load into Email dim - Started');

    mzb_bcv_dwh.prc_trunc_table('tbmzb_indiv_email_dim');
    EXECUTE IMMEDIATE '                 
    INSERT /*+ PARALLEL(16) */ INTO mzb_bcv_dwh.tbmzb_indiv_email_dim IED
      SELECT /*+ PARALLEL( 16) */
            te.mzb_indiv_email_id,
            te.mzb_indiv_id,
            te.mzb_email_id,
            email_addr,
            ''N'' primary_ind,
            NVL(e.emailable_ind, ''N''),
            src_email_addr,
            te.src_typ_cd,
            NVL(e.bounce_ind,''U''),
            bounce_reason,
            last_bounce_dt,
            NVL(e.email_valid_ind,''U''),
            email_valid_ind_updated_dt,
            email_valid_ind_updated_src,
            dp_email_hygiene_cd,
            NVL(dp_email_valid_ind,''U''),
            dp_email_valid_ind_updated_dt,
            evoa_email_hygiene_cd,
            NVL(evoa_email_valid_ind,''U''),
            evoa_updated_dt,
            NVL(supp_global_ind,''U''),
            supp_global_updated_dt,
            supp_global_updated_src,
            NVL(bad_email_ind,''U''),
            bad_email_updated_dt,
            bad_email_updated_src,
            bad_email_updated_reason,
            NVL(e.email_optin_ind,''U''),
            email_optin_updated_dt,
            email_optin_updated_src,
            trans_dt,
            store_num,
            register_num,
            trans_num,
            ''MZB_BCV_LOAD'', 
            SYSDATE, 
            ''MZB_BCV_LOAD'', 
            SYSDATE,
            e.sub_source_cd,
            NULL last_event_type,
            NULL last_event_tms,
            NULL days_last_sent,
            NULL days_last_clicked,
            NULL days_last_opened,
            NULL days_last_sftbnc,
            NULL c12_clicks
       FROM mzb_bcv_ods.tbmzb_email e,
            mzb_bcv_ods.tbmzb_individual ind,
            temp_email_dim te
      WHERE ind.mzb_indiv_id = ind.mzb_ref_indiv_id
        AND ind.mzb_indiv_id = te.mzb_indiv_id
        AND e.mzb_email_id = te.mzb_email_id
        ';

    lvtotcnt := SQL%ROWCOUNT;
    COMMIT;
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Table [TBMZB_INDIV_EMAIL_DIM] loaded with '|| lvtotcnt);     

    -- ADDED CODE BY NIKHIL TO RECOMPUTE PRIMARY FLAGS.     
   update /*+APPEND PARALLEL 16*/ MZB_BCV_DWH.TBMZB_INDIV_EMAIL_DIM DE set primary_ind = 'N' 
    where exists (select 1 FROM  TEMP_EMAIL_DIM D where d.mzb_indiv_id = de.mzb_indiv_id);

    lvtotcnt := SQL%ROWCOUNT;
    COMMIT;
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Table [TBMZB_INDIV_EMAIL_DIM] - PRIMARY_IND=N'|| lvtotcnt);  

    -- TO UPDATE THE PRIMARY_IND     
   MERGE /*+ APPEND PARALLEL 16*/INTO MZB_BCV_DWH.TBMZB_INDIV_EMAIL_DIM DE
      USING (SELECT  D.*,
                     RANK() OVER (PARTITION BY MZB_INDIV_ID ORDER BY -- DECODE(EMAILABLE_IND,'Y',1,'N',2,3) ASC NULLS LAST,
                                                                     DECODE(NVL(EMAIL_OPTIN_IND,'U'),'Y',1,'U',1,'N',3,4) ASC NULLS LAST,
                                                                            EMAIL_RNK ASC NULLS LAST) PF_RNK 
               FROM  TEMP_EMAIL_DIM D
               WHERE EMAILABLE_IND = 'Y') TMP -- ADDED LATER ON 5/1/2018 SO INVALID EMAILS ARE EXECLUDED FROM BECOMING PRIMARY.
     ON (DE.MZB_INDIV_ID = TMP.MZB_INDIV_ID AND PF_RNK = 1 AND DE.MZB_EMAIL_ID = TMP.MZB_EMAIL_ID and NVL(DE.SUPP_GLOBAL_IND,'N') <> 'Y')
    WHEN MATCHED THEN UPDATE  SET 
         PRIMARY_IND = 'Y';

    lvtotcnt := SQL%ROWCOUNT;
    COMMIT;
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Table [TBMZB_INDIV_EMAIL_DIM] - PRIMARY_IND=Y'|| lvtotcnt);          

    -- NEW LOGIC ADDED AS PART OF CR -020

    MERGE /*+ APPEND PARALLEL 16 */
          INTO mzb_bcv_dwh.tbmzb_indiv_email_dim dim
         USING mzb_bcv_ods.tbmzb_email e
            ON (dim.email_addr = e.email_addr)
    WHEN MATCHED
    THEN
        UPDATE SET
            dim.email_optin_ind =
                CASE
                    WHEN     NVL (e.supp_global_ind, 'U') = 'Y'
                         AND NVL (e.supp_global_updated_dt, '01-JAN-1900') >
                             e.email_optin_updated_dt
                    THEN
                        'N'
                    WHEN     NVL (e.supp_global_ind, 'U') = 'Y'
                         AND NVL (e.email_optin_ind, 'U') = 'Y'
                         AND NVL (e.supp_global_updated_dt, '01-JAN-1900') <
                             e.email_optin_updated_dt
                    THEN
                        'Y'
                    WHEN     NVL (e.supp_global_ind, 'U') = 'Y'
                         AND NVL (e.email_optin_ind, 'U') = 'U'
                    THEN
                        'N'
                    WHEN     NVL (e.supp_global_ind, 'U') = 'Y'
                         AND NVL (e.email_optin_ind, 'U') = 'N'
                    THEN
                        'N'
                    ELSE
                        e.email_optin_ind
                END,
            dim.email_optin_updated_dt =
                CASE
                    WHEN     NVL (e.supp_global_ind, 'U') = 'Y'
                         AND NVL (e.email_optin_ind, 'U') = 'U'
                    THEN
                        e.supp_global_updated_dt
                    ELSE
                        GREATEST (NVL (e.email_optin_updated_dt, SYSDATE),
                                  NVL (e.supp_global_updated_dt, '01-JAN-1900'))
                END;

    lvtotcnt := SQL%ROWCOUNT;
    COMMIT;
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Table [TBMZB_INDIV_EMAIL_DIM] - EMAIL_OPTIN_IND updated as per CR-020 with records '
    || lvtotcnt);

    -- UPDATING THE TABLE FOR EMAIL METRICS FROM ACTIVITY RESPONSE AS PER CR - 062
    MERGE INTO mzb_bcv_dwh.tbmzb_indiv_email_dim tgt
         USING mzb_bcv_ods.tbmzb_email_event_tms src
            ON (tgt.email_addr = src.email_addr)
    WHEN MATCHED
    THEN
        UPDATE SET tgt.last_event_type = src.last_event_type,
                   tgt.last_event_tms = src.last_event_tms,
                   tgt.days_last_sent = src.days_last_sent,
                   tgt.days_last_clicked = src.days_last_clicked,
                   tgt.days_last_opened = src.days_last_opened,
                   tgt.days_last_sftbnc = src.days_last_sftbnc,
                   tgt.c12_clicks = src.c12_clicks,
                   tgt.updated_id = USER,
                   tgt.updated_dt = SYSDATE;

    lvtotcnt := SQL%ROWCOUNT;
    COMMIT;
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Table [TBMZB_INDIV_EMAIL_DIM] - EMAIL METRICS updated as per CR-062 with records '
    || lvtotcnt); 

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Load into Email dim - Completed');


    PRC_PROCESS_STATUS ('PRC_LOAD_INDIV_EMAIL_DIM', 'C');

    MZB_BCV_DWH.PRC_GATHER_STATS ('TBMZB_INDIV_EMAIL_DIM');

  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PRC_PROCESS_STATUS ('PRC_LOAD_INDIV_EMAIL_DIM', 'E');
      mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'ERROR',' ERROR IN '|| gv_checkpoint|| ' '|| sqlerrm);

      raise_application_error(-20401,' ERROR IN  '|| gv_checkpoint|| ' '|| sqlerrm);

  END prc_load_indiv_email_dim;

   /**************************************************************************************************
   NAME:       PRC_LOAD_HOUSEHOLD_DIM
   PURPOSE:    PROCEDURE TO LOAD TBMZB_HOUSEHOLD_DIM TABLE 
   ***************************************************************************************************/
  PROCEDURE prc_load_household_dim ( p_execid NUMBER ) AS

  BEGIN
    gv_checkpoint := 'PRC_LOAD_HOUSEHOLD_DIM';
    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Load tbmzb_household_dim - Started');
    PRC_PROCESS_STATUS ('PRC_LOAD_HOUSEHOLD_DIM', 'R');

    mzb_bcv_dwh.prc_trunc_table('tbmzb_household_dim');

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','tbmzb_household_dim is truncated a will start');

    INSERT /*+ PARALLEL(HD, 16) */ INTO mzb_bcv_dwh.tbmzb_household_dim HD
     SELECT /*+ PARALLEL(IND, 16) */ 
            DISTINCT mzb_hh_id,
            'MZB_BCV_LOAD', 
            SYSDATE, 
            'MZB_BCV_LOAD', 
            SYSDATE  
       FROM mzb_bcv_ods.tbmzb_individual ind
      WHERE mzb_indiv_id = mzb_ref_indiv_id;

    COMMIT;

    pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Load tbmzb_household_dim - Completed');
    PRC_PROCESS_STATUS ('PRC_LOAD_HOUSEHOLD_DIM', 'C');

    MZB_BCV_DWH.PRC_GATHER_STATS ('TBMZB_HOUSEHOLD_DIM');

  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PRC_PROCESS_STATUS ('PRC_LOAD_HOUSEHOLD_DIM', 'E');
      mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'ERROR',' ERROR IN '|| gv_checkpoint|| ' '|| sqlerrm);

      raise_application_error(-20401,' ERROR IN  '|| gv_checkpoint|| ' '|| sqlerrm);

  END prc_load_household_dim;

   /**************************************************************************************************
   NAME:       PRC_COLLECT_DWH_COUNT
   PURPOSE:    PROCEDURE TO LOAD THE COUNT OF DWH TABLES INTO TABLE MZB_BCV_CORE.TMDM_DWH_AUDIT_LOG
   ***************************************************************************************************/

  PROCEDURE prc_collect_dwh_count (
    p_execid NUMBER,
    p_status OUT NUMBER
) AS
    v_dwh_count NUMBER;
    v_batch_id NUMBER;
    v_sqlquery VARCHAR2(32767);
    v_sqlquery1 VARCHAR2(32767);
    gv_checkpoint VARCHAR2(100);


   CURSOR cur_dwh_tables IS
        SELECT OBJECT_NAME
          FROM MZB_BCV_CORE.TMDM_DWH_METADATA_COUNTS
         WHERE owner = 'MZB_BCV_DWH' AND COLLECT_COUNTS = 'Y'
         ORDER BY OBJECT_NAME;

BEGIN

	gv_checkpoint := 'PRC_COLLECT_DWH_COUNT';
    p_status := 0;

        v_dwh_count := 0;
        v_sqlquery := 'SELECT max(mzb_batch_id) FROM MZB_BCV_CORE.TMDM_BATCH';

        EXECUTE IMMEDIATE v_sqlquery INTO
            v_batch_id;

        FOR tab_name IN cur_dwh_tables LOOP
            v_sqlquery1 := 'SELECT COUNT (*) FROM MZB_BCV_DWH'
            || '.'
            || tab_name.OBJECT_NAME;

            EXECUTE IMMEDIATE v_sqlquery1 INTO
                v_dwh_count;

            INSERT INTO mzb_bcv_core.tmdm_dwh_audit_log VALUES (
                v_batch_id,
                tab_name.OBJECT_NAME,
                v_dwh_count,
                user,
                SYSDATE
            );


            COMMIT;


        END LOOP;

		 mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'INFO','Collecting Counts for DWH Objects is done');


		mzb_bcv_core.prc_gather_stats ('TMDM_DWH_AUDIT_LOG');

        p_status    :=1;

    EXCEPTION


        WHEN OTHERS THEN
            ROLLBACK;
            mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid,gv_checkpoint,'ERROR',' ERROR IN '
            || gv_checkpoint
            || ' '
            || sqlerrm);

            raise_application_error(-20401,' ERROR IN  '
            || gv_checkpoint
            || ' '
            || sqlerrm);

    END prc_collect_dwh_count;

END PKG_BCV_LOAD_DWH_DIM;

/
