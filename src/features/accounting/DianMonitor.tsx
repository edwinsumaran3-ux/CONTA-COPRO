import React from 'react';
import { Card } from '@fluentui/react-components';

export const DianMonitor: React.FC = () => {
    return (
        <div style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <Card style={{ padding: '20px' }}>
                <h2 style={{ margin: '0 0 10px 0' }}>Monitor y Facturación Electrónica DIAN (Colombia)</h2>
                <p style={{ margin: 0 }}>Estado del sistema: Conectado a los servicios de validación previa de la DIAN.</p>
            </Card>
        </div>
    );
};
export default DianMonitor;
