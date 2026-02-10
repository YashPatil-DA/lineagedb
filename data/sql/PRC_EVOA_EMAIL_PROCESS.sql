--------------------------------------------------------
--  DDL for Procedure PRC_EVOA_EMAIL_PROCESS
--------------------------------------------------------
set define off;

  CREATE OR REPLACE EDITIONABLE PROCEDURE "MZB_BCV_STG"."PRC_EVOA_EMAIL_PROCESS" (
    p_execid  IN   NUMBER,
    p_status  OUT  NUMBER
) AS
    gv_checkpoint  VARCHAR2(30) := 'PRC_EVOA_EMAIL_PROCESS';
    gv_stg_count   NUMBER;
    gv_inv_count  NUMBER;
    gv_run_flg     NUMBER;
BEGIN
    --p_status := 0;

	/*This MERGE will prevent the unknown/null records from being selected over and over for additional EVOA processing*/
	MERGE INTO MZB_BCV_STG.STG_DPOUT_EVOA_HIST tgt
                 USING (SELECT DISTINCT cleansed_email_address,
                                        eh_code,
                                        bv_email_status,
                                        run_dt
                          FROM mzb_bcv_stg.stg_dpout_evoa) evoa
                    ON (tgt.cleansed_email_address = evoa.cleansed_email_address)
            WHEN MATCHED
            THEN
                UPDATE SET 
                tgt.bv_email_status = evoa.bv_email_status , 
				tgt.CREATED_ID = 'unknown re-processed',
                tgt.CREATED_DT = SYSDATE
				WHERE (tgt.bv_email_status ='unknown' or tgt.bv_email_status IS NULL) and TRUNC(tgt.RUN_DT) >= TRUNC(SYSDATE-7);

	gv_stg_count := SQL%rowcount;
	COMMIT;

    mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid, gv_checkpoint,
                                                      'INFO',
                                                      'unknown/null count - '
                                                      || gv_stg_count
                                                      || ' records updated in STG_DPOUT_EVOA_HIST.');


    /*To check where either any BV_EMAIL_STATUS is more than 90% of the total count*/

	select count(1) into gv_inv_count 
	from MZB_BCV_STG.STG_DPOUT_EVOA_CALCLTN 
	where src_email_address not in 
	(SELECT distinct src_email_address FROM mzb_bcv_stg.STG_DPOUT_EVOA_INVALID_TMP);

	Select count(1) into gv_run_flg from 
	(select BV_EMAIL_STATUS, cnt, round((cnt*100)/gv_inv_count,0) as prcnt   
	from 
	(Select BV_EMAIL_STATUS, count(1) as cnt from MZB_BCV_STG.STG_DPOUT_EVOA_CALCLTN 
	where src_email_address not in (SELECT distinct src_email_address FROM mzb_bcv_stg.STG_DPOUT_EVOA_INVALID_TMP) 
	group by BV_EMAIL_STATUS) A) B
	where B.prcnt > 90; 

	EXECUTE IMMEDIATE 'TRUNCATE TABLE MZB_BCV_STG.STG_DPOUT_EVOA';
	EXECUTE IMMEDIATE 'TRUNCATE TABLE MZB_BCV_STG.STG_DPOUT_EVOA_INVALID_TMP';

	IF gv_run_flg = 1 
	THEN	
		INSERT INTO mzb_bcv_stg.STG_DPOUT_EVOA_INVALID_TMP
			SELECT
				*
			FROM
				mzb_bcv_stg.stg_dpout_evoa_calcltn;
		gv_stg_count := SQL%rowcount;
		COMMIT;

		mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid, gv_checkpoint,
                                                      'INFO',
                                                      'Invalid EVOA counts '
                                                      || gv_stg_count
                                                      || ' loaded to STG_DPOUT_EVOA_INVALID_TMP table, it should be reprocess tomorrow.');

		p_status := 1;

	ELSE

		INSERT INTO mzb_bcv_stg.stg_dpout_evoa
			SELECT
				*
			FROM
				mzb_bcv_stg.stg_dpout_evoa_calcltn;
		gv_stg_count := SQL%rowcount;
		COMMIT;

		mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid, gv_checkpoint,
                                                      'INFO',
                                                      'EVOA file with '
                                                      || gv_stg_count
                                                      || ' records loaded to STG_DPOUT_EVOA table.');											  
		p_status := 0;
	END IF;

EXCEPTION
    WHEN OTHERS THEN
        ROLLBACK;
        mzb_bcv_load.pkg_process.create_batch_exec_log(p_execid, gv_checkpoint, 'ERROR',
                                                      ' ERROR IN '
                                                      || gv_checkpoint
                                                      || ' '
                                                      || sqlerrm);

        raise_application_error(-20401, ' ERROR IN  '
                                        || gv_checkpoint
                                        || ' '
                                        || sqlerrm);
END prc_evoa_email_process;	

/
